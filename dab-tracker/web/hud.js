// HUD drawing on a 2D canvas: chips, wrist-speed meter, status chip, hand boxes, banner, debug.
// `s` is the UI scale: min(canvas width, height) / 720. `inset` is {top, right, bottom, left} px.

import { config as C } from "./config.js";

const CHIP_FONT = "600 {px}px system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif";
const font = (px) => CHIP_FONT.replace("{px}", px.toFixed(1));

function chipSize(ctx, text, s) {
  ctx.font = font(C.CHIP_FONT_PX * s);
  const pad = C.CHIP_PAD_PX * s;
  return [C.CHIP_ACCENT_PX * s + pad + ctx.measureText(text).width + pad, pad * 2 + C.CHIP_FONT_PX * s];
}

export function drawChip(ctx, x, y, text, accent, s) {
  text = text.toUpperCase();
  const [w, h] = chipSize(ctx, text, s);
  const pad = C.CHIP_PAD_PX * s;
  const acc = Math.max(1, C.CHIP_ACCENT_PX * s);
  ctx.fillStyle = `rgba(0,0,0,${C.CHIP_ALPHA})`;
  ctx.fillRect(x, y, w, h);
  ctx.fillStyle = accent;
  ctx.fillRect(x, y, acc, h);
  ctx.fillStyle = C.CHIP_TEXT;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  ctx.fillText(text, x + acc + pad, y + h / 2 + 0.5);
  return [w, h];
}

export function statusText(cooldown, muted) {
  return `${cooldown ? "COOLDOWN" : "READY"}${muted ? " MUTED" : ""}`;
}

export function drawHud(ctx, st, s, inset) {
  const W = ctx.canvas.width;
  const H = ctx.canvas.height;
  const m = C.CHIP_MARGIN_PX * s;
  const left = inset.left + m;
  const top = inset.top + m;
  const [, h1] = drawChip(ctx, left, top, "DAB TRACKING", C.TEAL, s);
  const score = `DABS ${String(st.dabs).padStart(2, "0")} / HALF ${String(st.halves).padStart(2, "0")} / BEST ${st.best.toFixed(1)} SHOULDERS/S`;
  drawChip(ctx, left, top + h1 + C.CHIP_GAP_PX * s, score, C.AMBER, s);
  const fpsText = st.fps.toFixed(1);
  const [fw] = chipSize(ctx, fpsText, s);
  drawChip(ctx, W - inset.right - m - fw, top, fpsText, C.TEAL, s);

  // Meter: label chip above a bar at bottom-left; status chip to its right (or above it if narrow).
  const bw = C.METER_W * s;
  const bh = Math.max(2, C.METER_H * s);
  const x0 = left;
  const y0 = H - inset.bottom - m - bh;
  const [, lh] = chipSize(ctx, "WRIST SPEED", s);
  drawChip(ctx, x0, y0 - C.CHIP_GAP_PX * s - lh, "WRIST SPEED", C.TEAL, s);
  ctx.fillStyle = `rgba(0,0,0,${C.CHIP_ALPHA})`;
  ctx.fillRect(x0, y0, bw, bh);
  const frac = Math.min(Math.max(st.meter / C.METER_MAX, 0), 1);
  if (frac > 0) {
    ctx.fillStyle = st.meter >= st.threshold ? C.AMBER : C.METER_GREEN;
    ctx.fillRect(x0, y0, bw * frac, bh);
  }
  const tickX = x0 + bw * Math.min(st.threshold / C.METER_MAX, 1);
  const tw = Math.max(1, C.METER_TICK_PX * s);
  ctx.fillStyle = "#fff";
  ctx.fillRect(tickX - tw / 2, y0 - 2, tw, bh + 4);

  const status = statusText(st.cooldown, st.muted);
  const [sw, sh] = chipSize(ctx, status, s);
  let sx = x0 + bw + C.STATUS_GAP_PX * s;
  let sy = y0 + bh - sh;
  if (sx + sw > W - inset.right - m) {
    sx = W - inset.right - m - sw; // narrow portrait: right-align above the meter row
    sy = y0 - C.CHIP_GAP_PX * s - lh - C.CHIP_GAP_PX * s - sh;
  }
  drawChip(ctx, sx, sy, status, st.cooldown ? C.AMBER : C.TEAL, s);
  if (st.banner) drawBanner(ctx, s);
}

export function drawBanner(ctx, s, text = C.BANNER_TEXT) {
  const W = ctx.canvas.width;
  const H = ctx.canvas.height;
  let px = C.BANNER_FONT_PX * s;
  ctx.font = `700 ${px}px system-ui, Arial, sans-serif`;
  const maxW = W * 0.92;
  const w = ctx.measureText(text).width;
  if (w > maxW) {
    px *= maxW / w;
    ctx.font = `700 ${px}px system-ui, Arial, sans-serif`;
  }
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const sh = Math.max(1, C.BANNER_SHADOW_PX * s);
  ctx.fillStyle = "#000";
  ctx.fillText(text, W / 2 + sh, H / 2 + sh);
  ctx.fillStyle = "#fff";
  ctx.fillText(text, W / 2, H / 2);
  ctx.textAlign = "left";
}

export function drawHandBox(ctx, box, label, s) {
  const color = label === "Left" ? C.LEFT_HAND_COLOR : C.RIGHT_HAND_COLOR;
  const [x0, y0, x1, y1] = box;
  ctx.save();
  ctx.globalAlpha = C.BOX_LINE_ALPHA;
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  ctx.strokeRect(x0, y0, x1 - x0, y1 - y0);
  ctx.restore();
  const L = C.BOX_BRACKET_PX * s;
  ctx.strokeStyle = color;
  ctx.lineWidth = Math.max(1, C.BOX_BRACKET_THICKNESS * s);
  ctx.lineCap = "round";
  ctx.beginPath();
  for (const [cx, cy, dx, dy] of [[x0, y0, 1, 1], [x1, y0, -1, 1], [x0, y1, 1, -1], [x1, y1, -1, -1]]) {
    ctx.moveTo(cx + dx * L, cy);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx, cy + dy * L);
  }
  ctx.stroke();
  const fs = C.TAG_FONT_PX * s;
  ctx.font = font(fs);
  const pad = Math.max(2, 4 * s);
  const tw = ctx.measureText(label).width;
  const th = fs + 2 * pad;
  const ty = Math.max(0, y0 - th - Math.max(2, 4 * s));
  ctx.fillStyle = `rgba(0,0,0,${C.TAG_ALPHA})`;
  ctx.fillRect(x0, ty, tw + 2 * pad, th);
  ctx.fillStyle = color;
  ctx.fillRect(x0, ty, Math.max(1, 2 * s), th);
  ctx.fillStyle = "#fff";
  ctx.textBaseline = "middle";
  ctx.fillText(label, x0 + pad + 1, ty + th / 2);
}

export function drawDebug(ctx, posePoints, trails, detector, s, inset, paused, turned) {
  ctx.fillStyle = "#fff";
  for (const [x, y, v] of posePoints) {
    if (v >= C.MIN_VISIBILITY) {
      ctx.beginPath();
      ctx.arc(x, y, 3 * s + 1, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.lineWidth = 2 * s + 1;
  for (const [color, trail] of trails) {
    if (trail.length < 2) continue;
    ctx.strokeStyle = color;
    ctx.beginPath();
    trail.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.stroke();
  }
  if (!C.REQUIRE_CROSS) return;
  let lines;
  if (paused) lines = [["SHOULDERS NOT VISIBLE - DETECTION PAUSED", false]];
  else if (turned) lines = [["TURNED AWAY - DETECTION PAUSED", false]];
  else if (!Object.keys(detector.crossDebug).length) lines = [["NO WRIST VISIBLE", false]];
  else {
    lines = ["right", "left"]
      .filter((a) => detector.crossDebug[a])
      .map((a) => {
        const [side, drop, speed] = detector.crossDebug[a];
        const ok = side <= C.CROSS_LINE && drop <= C.CROSS_MAX_DROP && speed >= detector.threshold;
        return [
          `${a} centre ${side >= 0 ? "+" : ""}${side.toFixed(2)} drop ${drop >= 0 ? "+" : ""}${drop.toFixed(2)} speed ${speed.toFixed(1)}/${detector.threshold.toFixed(1)}`,
          ok,
        ];
      });
  }
  let y = inset.top + 110 * s;
  for (const [text, ok] of lines) {
    const [, h] = drawChip(ctx, inset.left + C.CHIP_MARGIN_PX * s, y, text, ok ? C.TEAL : C.AMBER, s);
    y += h + C.CHIP_GAP_PX * s;
  }
}
