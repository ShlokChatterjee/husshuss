// HUSS pops: cached outlined sprites (Fredoka), random colour/tilt, grow-settle-drift-fade.

import { config as C } from "./config.js";

export function popScale(age) {
  if (age < C.POP_GROW_S) {
    const p = age / C.POP_GROW_S;
    return C.POP_START_SCALE + (C.POP_PEAK_SCALE - C.POP_START_SCALE) * (1 - (1 - p) ** 3);
  }
  if (age < C.POP_SETTLE_S) {
    const p = (age - C.POP_GROW_S) / (C.POP_SETTLE_S - C.POP_GROW_S);
    return C.POP_PEAK_SCALE + (1 - C.POP_PEAK_SCALE) * p;
  }
  return 1;
}

export function popOpacity(age) {
  if (age <= C.POP_FADE_START_S) return 1;
  return Math.max(0, 1 - (age - C.POP_FADE_START_S) / (C.POP_LIFE_S - C.POP_FADE_START_S));
}

function shade(hex, f) {
  const n = parseInt(hex.slice(1), 16);
  const r = Math.round(((n >> 16) & 255) * f);
  const g = Math.round(((n >> 8) & 255) * f);
  const b = Math.round((n & 255) * f);
  return `rgb(${r},${g},${b})`;
}

function renderSprite(fill, s) {
  const size = C.POP_FONT_SIZE * s * C.POP_PEAK_SCALE; // rendered at peak so animation only shrinks
  const stroke = Math.max(1, C.POP_STROKE_PX * s * C.POP_PEAK_SCALE);
  const fontStr = `${C.POP_FONT_WEIGHT} ${size}px ${C.POP_FONT_FAMILY}, system-ui, sans-serif`;
  const probe = document.createElement("canvas").getContext("2d");
  probe.font = fontStr;
  const m = probe.measureText(C.POP_WORD);
  const pad = stroke + 4;
  const w = Math.ceil(m.width + 2 * pad);
  const asc = m.actualBoundingBoxAscent || size * 0.8;
  const desc = m.actualBoundingBoxDescent || size * 0.1;
  const h = Math.ceil(asc + desc + 2 * pad);
  const cv = document.createElement("canvas");
  cv.width = w;
  cv.height = h;
  const ctx = cv.getContext("2d");
  ctx.font = fontStr;
  ctx.textBaseline = "alphabetic";
  ctx.lineJoin = "round";
  ctx.lineWidth = stroke * 2; // canvas strokes are centred on the outline
  ctx.strokeStyle = shade(fill, C.POP_STROKE_SHADE);
  ctx.fillStyle = fill;
  ctx.strokeText(C.POP_WORD, pad, pad + asc);
  ctx.fillText(C.POP_WORD, pad, pad + asc);
  return cv;
}

function rotatedSize(w, h, deg) {
  const a = (deg * Math.PI) / 180;
  const c = Math.abs(Math.cos(a));
  const s = Math.abs(Math.sin(a));
  return [w * c + h * s, w * s + h * c];
}

export class PopManager {
  constructor(rng = Math.random) {
    this.rng = rng;
    this.pops = [];
    this.lastColor = -1;
    this.s = 0;
    this.sprites = [];
  }

  /** Re-render sprites when the UI scale changes (rotation, resize). */
  setScale(s) {
    if (Math.abs(s - this.s) < 1e-3) return;
    this.s = s;
    this.sprites = C.POP_COLORS.map((c) => renderSprite(c, s));
  }

  #nextColor() {
    const choices = this.sprites.map((_, i) => i).filter((i) => i !== this.lastColor);
    this.lastColor = choices[Math.floor(this.rng() * choices.length)];
    return this.lastColor;
  }

  spawn(x, y, direction, t, W, H) {
    const s = this.s;
    const r = this.rng;
    const color = this.#nextColor();
    const angle = (r() * 2 - 1) * C.POP_TILT_DEG;
    const sign = direction === "right" ? 1 : -1;
    x += sign * (C.POP_PUSH_MIN_PX + r() * (C.POP_PUSH_MAX_PX - C.POP_PUSH_MIN_PX)) * s;
    x += (r() * 2 - 1) * C.POP_JITTER_PX * s;
    y += (r() * 2 - 1) * C.POP_JITTER_PX * s;
    const sp = this.sprites[color];
    const [rw, rh] = rotatedSize(sp.width, sp.height, angle);
    const drift = C.POP_DRIFT_PX * s;
    x = Math.min(Math.max(x, rw / 2), W - rw / 2);
    y = Math.min(Math.max(y, rh / 2 + drift), H - rh / 2);
    this.pops.push({ color, x, y, angle, t0: t });
    if (this.pops.length > C.POP_MAX) this.pops.shift();
  }

  draw(ctx, t) {
    this.pops = this.pops.filter((p) => t - p.t0 < C.POP_LIFE_S);
    for (const p of this.pops) {
      const age = t - p.t0;
      const k = popScale(age) / C.POP_PEAK_SCALE;
      const sp = this.sprites[p.color];
      const cy = p.y - C.POP_DRIFT_PX * this.s * (age / C.POP_LIFE_S);
      ctx.save();
      ctx.globalAlpha = popOpacity(age);
      ctx.translate(p.x, cy);
      ctx.rotate((-p.angle * Math.PI) / 180);
      ctx.scale(k, k);
      ctx.drawImage(sp, -sp.width / 2, -sp.height / 2);
      ctx.restore();
    }
  }

  clear() {
    this.pops.length = 0;
  }
}
