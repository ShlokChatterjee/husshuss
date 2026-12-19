// Swipe and Huss Huss cross detection: a pure-logic port of ../detector.py (no DOM, no MediaPipe).
// Positions are pixels, times are seconds, points are [x, y, visibility].

import { config as defaultConfig } from "./config.js";

export const ARMS = ["right", "left"]; // the user's real sides
const IDLE = "idle";
const SWIPING = "swiping";
const EPS = 1e-9;

export function formatLog(isDab, direction, peak, shoulderM) {
  const word = isDab ? "DAB!" : "HALF DAB!";
  return `${word} ${direction} swipe / ${peak.toFixed(1)} shoulders/s / ~${(peak * shoulderM).toFixed(1)} m/s`;
}

function newArm() {
  return {
    history: [], // [t, x, y]
    speed: 0,
    state: IDLE,
    swipe: null,
    cooldownUntil: 0,
    inward: [], // [t, speed toward the other side]
    crossArmed: false,
  };
}

export class Detector {
  constructor(cfg = defaultConfig) {
    this.cfg = cfg;
    this.threshold = cfg.REQUIRE_CROSS ? cfg.CROSS_SPEED_THRESHOLD : cfg.SPEED_THRESHOLD;
    this.widthHist = [];
    this.crossDebug = {}; // arm: [side, drop, speed]
    this.arms = { right: newArm(), left: newArm() };
    this.shoulderPx = null;
    this.meter = 0;
    this.pending = [];
    this.home = {};
    this.resetCounters();
  }

  resetCounters() {
    this.dabs = 0;
    this.halves = 0;
    this.best = 0;
  }

  coolingDown(t) {
    return Object.values(this.arms).some((a) => a.state === SWIPING || t < a.cooldownUntil);
  }

  /** One frame. shoulders: [[x,y,v],[x,y,v]] (right arm's, left arm's) or null. */
  update(t, shoulders, wrists) {
    const cfg = this.cfg;
    const triggers = [];
    let paused = true;
    let turned = false;
    this.home = {};
    if (shoulders) {
      const [[x1, y1, v1], [x2, y2, v2]] = shoulders;
      if (v1 >= cfg.MIN_VISIBILITY && v2 >= cfg.MIN_VISIBILITY) {
        const width = Math.hypot(x2 - x1, y2 - y1);
        this.widthHist.push([t, width]);
        while (t - this.widthHist[0][0] > cfg.TURN_REF_S) this.widthHist.shift();
        const widest = Math.max(...this.widthHist.map((w) => w[1]));
        turned = width < cfg.TURN_WIDTH_RATIO * widest;
        if (this.shoulderPx === null) this.shoulderPx = width;
        else if (!turned) {
          const a = cfg.SHOULDER_EMA_ALPHA;
          this.shoulderPx = a * width + (1 - a) * this.shoulderPx;
        }
        paused = this.shoulderPx <= 1;
        this.shoulderY = (y1 + y2) / 2;
        this.midX = (x1 + x2) / 2;
        const s = Math.sign(x1 - x2) || 1;
        this.home = { right: s, left: -s };
      }
    }

    const minVis = cfg.REQUIRE_CROSS ? cfg.CROSS_MIN_VISIBILITY : cfg.MIN_VISIBILITY;
    for (const name of ARMS) {
      const arm = this.arms[name];
      const w = wrists[name];
      if (paused || turned || !w || w[2] < minVis) {
        arm.history.length = 0;
        arm.speed = 0;
        this.#endSwipeIfDue(arm, t, arm.state === SWIPING);
        continue;
      }
      const trig = this.#updateArm(name, arm, t, w);
      if (trig) triggers.push(trig);
    }

    if (turned) {
      for (const arm of Object.values(this.arms)) arm.crossArmed = false;
    } else if (cfg.REQUIRE_CROSS && !paused) {
      triggers.push(...this.#checkCross(t, wrists));
    }

    const target = Math.max(this.arms.right.speed, this.arms.left.speed);
    const a = cfg.METER_EMA_ALPHA;
    this.meter = a * target + (1 - a) * this.meter;
    if (target === 0 && this.meter < 0.05) this.meter = 0;
    return { triggers, logs: this.#readyLogs(t), paused, turned };
  }

  #updateArm(name, arm, t, w) {
    const cfg = this.cfg;
    const [x, y] = w;
    arm.history.push([t, x, y]);
    while (arm.history.length && t - arm.history[0][0] > cfg.HISTORY_MS / 1000 + EPS) {
      arm.history.shift();
    }
    const window = cfg.SPEED_WINDOW_MS / 1000 - EPS;
    let old = null;
    for (let i = arm.history.length - 1; i >= 0; i--) {
      if (t - arm.history[i][0] >= window) {
        old = arm.history[i];
        break;
      }
    }
    if (!old) {
      arm.speed = 0;
      this.#endSwipeIfDue(arm, t);
      return null;
    }
    const S = this.shoulderPx;
    const dt = t - old[0];
    const dx = x - old[1];
    const dy = y - old[2];
    const v = dx / dt / S;
    arm.speed = Math.abs(v);

    if (cfg.REQUIRE_CROSS) {
      arm.inward.push([t, Math.max(0, -v * this.home[name])]);
      return null;
    }
    if (arm.state === IDLE) {
      if (
        t >= arm.cooldownUntil &&
        Math.abs(v) >= this.threshold &&
        Math.abs(dx) >= cfg.MIN_TRAVEL * S &&
        Math.abs(dy) <= cfg.MAX_VERTICAL_RATIO * Math.abs(dx)
      ) {
        const direction = dx > 0 ? "right" : "left";
        const swipe = { arm: name, direction, tFire: t, peak: Math.abs(v), finalized: false };
        arm.state = SWIPING;
        arm.swipe = swipe;
        const merged = this.#mergeOrCount(swipe, t);
        return { arm: name, direction, x, y, merged };
      }
    } else {
      arm.swipe.peak = Math.max(arm.swipe.peak, Math.abs(v));
      this.#endSwipeIfDue(arm, t);
    }
    return null;
  }

  #checkCross(t, wrists) {
    const cfg = this.cfg;
    const S = this.shoulderPx;
    const out = [];
    const debug = {};
    for (const name of ARMS) {
      const arm = this.arms[name];
      while (arm.inward.length && t - arm.inward[0][0] > cfg.CROSS_SPEED_WINDOW_S + EPS) {
        arm.inward.shift();
      }
      const peak = arm.inward.reduce((m, [, v]) => Math.max(m, v), 0);
      const w = wrists[name];
      if (!w || w[2] < cfg.CROSS_MIN_VISIBILITY) continue;
      const side = ((w[0] - this.midX) * this.home[name]) / S; // + = own side
      const drop = (w[1] - this.shoulderY) / S;
      debug[name] = [side, drop, peak];
      if (side >= cfg.CROSS_RELEASE) arm.crossArmed = true;
      if (side > cfg.CROSS_LINE || drop > cfg.CROSS_MAX_DROP) continue;
      if (!arm.crossArmed) continue;
      if (t < arm.cooldownUntil) {
        arm.crossArmed = false; // a crossing inside the cooldown is dropped, not delayed
        continue;
      }
      if (peak < this.threshold) continue;
      arm.crossArmed = false;
      const direction = this.home[name] > 0 ? "left" : "right"; // inward on screen
      const swipe = { arm: name, direction, tFire: t, peak, finalized: true };
      this.best = Math.max(this.best, peak);
      arm.cooldownUntil = t + cfg.COOLDOWN_S;
      arm.inward.length = 0;
      const merged = this.#mergeOrCount(swipe, t);
      out.push({ arm: name, direction, x: w[0], y: w[1], merged });
    }
    this.crossDebug = debug;
    return out;
  }

  #mergeOrCount(swipe, t) {
    const cfg = this.cfg;
    for (const rec of this.pending) {
      const first = rec.swipes[0];
      if (
        rec.swipes.length === 1 &&
        first.arm !== swipe.arm &&
        (first.direction === swipe.direction || !cfg.DAB_MERGE_SAME_DIRECTION) &&
        t - first.tFire <= cfg.DAB_MERGE_S + EPS
      ) {
        rec.swipes.push(swipe);
        this.halves -= 1;
        this.dabs += 1;
        return true;
      }
    }
    this.pending.push({ swipes: [swipe] });
    this.halves += 1;
    return false;
  }

  #endSwipeIfDue(arm, t, force = false) {
    if (arm.state !== SWIPING) return;
    const swipe = arm.swipe;
    const tooLong = t - swipe.tFire > this.cfg.SWIPE_MAX_MS / 1000 + EPS;
    const slow = arm.speed < this.cfg.SWIPE_END_RATIO * this.threshold;
    if (force || slow || tooLong) {
      arm.state = IDLE;
      arm.swipe = null;
      arm.cooldownUntil = t + this.cfg.COOLDOWN_S;
      swipe.finalized = true;
      this.best = Math.max(this.best, swipe.peak);
    }
  }

  #readyLogs(t, flush = false) {
    const out = [];
    const keep = [];
    for (const rec of this.pending) {
      const isDab = rec.swipes.length > 1;
      const done = rec.swipes.every((s) => s.finalized);
      const windowClosed = isDab || t - rec.swipes[0].tFire >= this.cfg.DAB_MERGE_S;
      if (flush || (done && windowClosed)) {
        const peak = Math.max(...rec.swipes.map((s) => s.peak));
        out.push(formatLog(isDab, rec.swipes[0].direction, peak, this.cfg.SHOULDER_WIDTH_M));
      } else keep.push(rec);
    }
    this.pending = keep;
    return out;
  }

  flush(t) {
    for (const arm of Object.values(this.arms)) this.#endSwipeIfDue(arm, t, true);
    return this.#readyLogs(t, true);
  }

  wristTrail(arm) {
    return this.arms[arm].history.map(([, x, y]) => [x, y]);
  }
}
