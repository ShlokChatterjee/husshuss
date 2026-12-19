// Port of key cases from ../../tests/test_detector.py. Run: node --test web/tests
import { test } from "node:test";
import assert from "node:assert/strict";
import { config } from "../config.js";
import { Detector, formatLog } from "../detector.js";

const FPS = 30;
const DT = 1 / FPS;
const S = 200;
const SHOULDERS = [
  [740, 300, 1],
  [540, 300, 1],
];
const CLASSIC = { ...config, REQUIRE_CROSS: false, DAB_MERGE_SAME_DIRECTION: true };
const pf = (speed) => speed * S * DT; // px per frame for a speed in shoulder-widths/s

class Sim {
  constructor(cfg = config, right = [820, 280], left = [560, 280]) {
    this.det = new Detector(cfg);
    this.t = 0;
    this.pos = { right: [...right], left: [...left] };
    this.triggers = [];
    this.logs = [];
  }
  step({ right = [0, 0], left = [0, 0], vis = {}, shoulders = SHOULDERS } = {}) {
    this.t += DT;
    const wrists = {};
    for (const [arm, [dx, dy]] of [["right", right], ["left", left]]) {
      this.pos[arm][0] += dx;
      this.pos[arm][1] += dy;
      wrists[arm] = [...this.pos[arm], vis[arm] ?? 1];
    }
    const res = this.det.update(this.t, shoulders, wrists);
    this.triggers.push(...res.triggers);
    this.logs.push(...res.logs);
    return res;
  }
  hold(n, kw = {}) {
    for (let i = 0; i < n; i++) this.step(kw);
  }
  swipe(arm, speed, n) {
    for (let i = 0; i < n; i++) this.step({ [arm]: [pf(speed), 0] });
  }
}

const crossSim = (right = 820, left = 560, y = 280) => {
  const sim = new Sim(config, [right, y], [left, y]);
  sim.hold(10);
  return sim;
};

test("log line format matches the Python app", () => {
  assert.equal(formatLog(false, "right", 5.2, 0.33), "HALF DAB! right swipe / 5.2 shoulders/s / ~1.7 m/s");
});

test("classic: fast swipe fires once with its direction", () => {
  const sim = new Sim(CLASSIC, [800, 400], [480, 400]);
  sim.hold(10);
  sim.swipe("right", 8, 6);
  sim.hold(20);
  assert.equal(sim.triggers.length, 1);
  assert.equal(sim.triggers[0].direction, "right");
  assert.match(sim.logs[0], /^HALF DAB! right swipe/);
});

test("classic: slow motion never fires", () => {
  const sim = new Sim(CLASSIC, [800, 400], [480, 400]);
  for (let i = 0; i < 120; i++) {
    const s = Math.floor(i / 15) % 2 ? -1 : 1;
    sim.step({ right: [s * pf(2), 0], left: [-s * pf(2), 0] });
  }
  assert.equal(sim.triggers.length, 0);
});

test("cross: right wrist sweeping to the centre line counts", () => {
  const sim = crossSim();
  sim.swipe("right", -8, 6);
  sim.hold(20);
  assert.deepEqual(sim.triggers.map((t) => [t.arm, t.direction]), [["right", "left"]]);
});

test("cross: swinging out to its own side does not count", () => {
  const sim = crossSim(700);
  sim.swipe("right", 8, 6);
  sim.hold(20);
  assert.equal(sim.triggers.length, 0);
});

test("cross: alternating arms each count", () => {
  const sim = crossSim(760, 520, 300);
  for (let i = 0; i < 3; i++) {
    sim.swipe("right", -6, 6);
    sim.swipe("right", 6, 6);
    sim.hold(3);
    sim.swipe("left", 6, 6);
    sim.swipe("left", -6, 6);
    sim.hold(3);
  }
  assert.deepEqual(sim.triggers.map((t) => t.arm), ["right", "left", "right", "left", "right", "left"]);
});

test("cross: both arms together make one DAB", () => {
  const sim = crossSim(820, 460);
  for (let i = 0; i < 6; i++) sim.step({ right: [pf(-8), 0], left: [pf(8), 0] });
  sim.hold(20);
  assert.equal(sim.det.dabs, 1);
  assert.equal(sim.det.halves, 0);
  assert.equal(sim.logs.length, 1);
  assert.match(sim.logs[0], /^DAB!/);
});

test("cross: low swing below the chest does not count", () => {
  const sim = crossSim(820, 560, 520);
  sim.swipe("right", -8, 6);
  sim.hold(20);
  assert.equal(sim.triggers.length, 0);
});

test("turning sideways pauses detection", () => {
  const sim = crossSim(800, 480);
  for (const half of [90, 78, 66, 54, 42, 30, 18, 10, 10, 10]) {
    sim.t += DT;
    const sh = [[640 + half, 300, 1], [640 - half, 300, 1]];
    const wr = { right: [640 + 1.6 * half, 280, 1], left: [640 - 1.6 * half, 280, 1] };
    const res = sim.det.update(sim.t, sh, wr);
    sim.triggers.push(...res.triggers);
  }
  assert.equal(sim.triggers.length, 0);
});

test("low shoulder visibility pauses detection", () => {
  const sim = crossSim();
  const low = [[740, 300, 0.3], [540, 300, 1]];
  for (let i = 0; i < 6; i++) assert.ok(sim.step({ right: [pf(-8), 0], shoulders: low }).paused);
  assert.equal(sim.triggers.length, 0);
});

test("audio: silence splitting finds three tones", async () => {
  const { splitOnSilence } = await import("../audio.js");
  const rate = 44100;
  const parts = [];
  const tone = (ms) => Float32Array.from({ length: (rate * ms) / 1000 }, (_, i) => 0.5 * Math.abs(Math.sin((2 * Math.PI * 440 * i) / rate)));
  const gap = (ms) => new Float32Array((rate * ms) / 1000);
  for (const p of [gap(100), tone(300), gap(200), tone(250), gap(150), tone(400), gap(300)]) parts.push(...p);
  const ranges = splitOnSilence(Float32Array.from(parts), rate);
  assert.equal(ranges.length, 3);
});
