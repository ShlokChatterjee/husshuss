"""HUD drawing: chips, wrist-speed meter, status chip, hand boxes, step-back banner."""

from __future__ import annotations

import cv2
import numpy as np

import config

FONT = cv2.FONT_HERSHEY_SIMPLEX
BANNER_FONT = cv2.FONT_HERSHEY_DUPLEX
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def bgr(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)


TEAL, LAVENDER, AMBER = bgr(config.TEAL), bgr(config.LAVENDER), bgr(config.AMBER)
GREEN = bgr(config.METER_GREEN)
TEXT = bgr(config.CHIP_TEXT)


def ui_scale(frame) -> float:
    return frame.shape[1] / 1280


def _blend_rect(frame, x0, y0, x1, y1, color, alpha):
    h, w = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        return
    roi = frame[y0:y1, x0:x1]
    overlay = np.empty_like(roi)
    overlay[:] = color
    cv2.addWeighted(overlay, alpha, roi, 1 - alpha, 0, dst=roi)


def chip_size(text: str, s: float) -> tuple[int, int]:
    (tw, th), base = cv2.getTextSize(text, FONT, config.CHIP_FONT_SCALE * s, 1)
    pad = round(config.CHIP_PAD_PX * s)
    accent = round(config.CHIP_ACCENT_PX * s)
    return accent + pad + tw + pad, pad + th + base + pad


def draw_chip(frame, x: int, y: int, text: str, accent, s: float | None = None):
    """Dark 60% chip with a left accent bar; (x, y) is the top-left. Returns (w, h)."""
    s = ui_scale(frame) if s is None else s
    text = text.upper()
    w, h = chip_size(text, s)
    pad = round(config.CHIP_PAD_PX * s)
    acc = max(1, round(config.CHIP_ACCENT_PX * s))
    _blend_rect(frame, x, y, x + w, y + h, BLACK, config.CHIP_ALPHA)
    cv2.rectangle(frame, (x, y), (x + acc - 1, y + h - 1), accent, -1)
    (_, th), _ = cv2.getTextSize(text, FONT, config.CHIP_FONT_SCALE * s, 1)
    cv2.putText(
        frame,
        text,
        (x + acc + pad, y + pad + th),
        FONT,
        config.CHIP_FONT_SCALE * s,
        TEXT,
        1,
        cv2.LINE_AA,
    )
    return w, h


def draw_meter(frame, value: float, threshold: float, s: float | None = None):
    """Speed bar at bottom-left with its label chip above. Returns the bar rect."""
    s = ui_scale(frame) if s is None else s
    h = frame.shape[0]
    m = round(config.CHIP_MARGIN_PX * s)
    bw, bh = round(config.METER_W * s), max(2, round(config.METER_H * s))
    x0, y0 = m, h - m - bh
    _, lh = chip_size("WRIST SPEED", s)
    draw_chip(frame, x0, y0 - round(config.CHIP_GAP_PX * s) - lh, "WRIST SPEED", TEAL, s)
    _blend_rect(frame, x0, y0, x0 + bw, y0 + bh, BLACK, config.CHIP_ALPHA)
    frac = min(max(value / config.METER_MAX, 0.0), 1.0)
    fill = round(bw * frac)
    if fill > 0:
        color = AMBER if value >= threshold else GREEN
        cv2.rectangle(frame, (x0, y0), (x0 + fill - 1, y0 + bh - 1), color, -1)
    tick_x = x0 + round(bw * min(threshold / config.METER_MAX, 1.0))
    tw = max(1, round(config.METER_TICK_PX * s))
    cv2.rectangle(
        frame, (tick_x - tw // 2, y0 - 2), (tick_x - tw // 2 + tw - 1, y0 + bh + 1), WHITE, -1
    )
    return x0, y0, x0 + bw, y0 + bh


def status_text(cooldown: bool, muted: bool) -> str:
    state = "COOLDOWN" if cooldown else "READY"
    if muted:
        state += " MUTED"
    return f"{state} / Q TO EXIT"


def draw_status(frame, bar_rect, cooldown: bool, muted: bool, s: float | None = None):
    s = ui_scale(frame) if s is None else s
    text = status_text(cooldown, muted)
    _, ch = chip_size(text, s)
    x = bar_rect[2] + round(config.STATUS_GAP_PX * s)
    y = bar_rect[3] - ch
    draw_chip(frame, x, y, text, AMBER if cooldown else TEAL, s)


def draw_banner(frame, text: str = config.BANNER_TEXT):
    s = ui_scale(frame)
    scale = config.BANNER_FONT_SCALE * s
    thick = max(1, round(2 * s))
    (tw, th), _ = cv2.getTextSize(text, BANNER_FONT, scale, thick)
    h, w = frame.shape[:2]
    x, y = (w - tw) // 2, (h + th) // 2
    sh = max(1, round(config.BANNER_SHADOW_PX * s))
    cv2.putText(frame, text, (x + sh, y + sh), BANNER_FONT, scale, BLACK, thick, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), BANNER_FONT, scale, WHITE, thick, cv2.LINE_AA)


def draw_hand_box(frame, box, label: str):
    """Thin 40% rectangle, solid corner brackets, and a small Left/Right tag."""
    s = ui_scale(frame)
    color = bgr(config.LEFT_HAND_COLOR if label == "Left" else config.RIGHT_HAND_COLOR)
    x0, y0, x1, y1 = box
    h, w = frame.shape[:2]
    rx0, ry0, rx1, ry1 = max(0, x0), max(0, y0), min(w, x1 + 1), min(h, y1 + 1)
    if rx1 > rx0 and ry1 > ry0:
        roi = frame[ry0:ry1, rx0:rx1]
        lines = roi.copy()
        cv2.rectangle(lines, (x0 - rx0, y0 - ry0), (x1 - rx0, y1 - ry0), color, 1)
        cv2.addWeighted(lines, config.BOX_LINE_ALPHA, roi, 1 - config.BOX_LINE_ALPHA, 0, dst=roi)
    L = round(config.BOX_BRACKET_PX * s)
    t = max(1, round(config.BOX_BRACKET_THICKNESS * s))
    for cx, cy, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        cv2.line(frame, (cx, cy), (cx + dx * L, cy), color, t, cv2.LINE_AA)
        cv2.line(frame, (cx, cy), (cx, cy + dy * L), color, t, cv2.LINE_AA)
    fs = config.TAG_FONT_SCALE * s
    (tw, th), base = cv2.getTextSize(label, FONT, fs, 1)
    pad = max(2, round(4 * s))
    tx0, ty1 = x0, max(th + base + 2 * pad, y0 - max(2, round(4 * s)))
    ty0 = ty1 - (th + base + 2 * pad)
    _blend_rect(frame, tx0, ty0, tx0 + tw + 2 * pad, ty1, BLACK, config.TAG_ALPHA)
    cv2.rectangle(frame, (tx0, ty0), (tx0 + max(1, round(2 * s)) - 1, ty1 - 1), color, -1)
    cv2.putText(frame, label, (tx0 + pad + 1, ty1 - pad - base), FONT, fs, WHITE, 1, cv2.LINE_AA)


def draw_hud(
    frame,
    *,
    dabs: int,
    halves: int,
    best: float,
    fps: float,
    meter: float,
    threshold: float,
    cooldown: bool,
    muted: bool,
    banner: bool,
):
    s = ui_scale(frame)
    m = round(config.CHIP_MARGIN_PX * s)
    _, h1 = draw_chip(frame, m, m, "DAB TRACKING", TEAL, s)
    score = f"DABS {dabs:02d} / HALF {halves:02d} / BEST {best:.1f} SHOULDERS/S"
    draw_chip(frame, m, m + h1 + round(config.CHIP_GAP_PX * s), score, AMBER, s)
    fps_text = f"{fps:.1f}"
    fw, _ = chip_size(fps_text, s)
    draw_chip(frame, frame.shape[1] - m - fw, m, fps_text, TEAL, s)
    bar = draw_meter(frame, meter, threshold, s)
    draw_status(frame, bar, cooldown, muted, s)
    if banner:
        draw_banner(frame)


def draw_debug(frame, pose_points, trails):
    """Landmark dots and wrist trails, toggled with D."""
    for x, y, v in pose_points:
        if v >= config.MIN_VISIBILITY:
            cv2.circle(frame, (int(x), int(y)), 3, WHITE, -1, cv2.LINE_AA)
    for color, trail in trails:
        pts = np.array([(int(x), int(y)) for x, y in trail], np.int32)
        if len(pts) > 1:
            cv2.polylines(frame, [pts], False, color, 2, cv2.LINE_AA)


def draw_cross_debug(frame, detector, paused: bool, turned: bool = False):
    """Live crossing-hands readout (D key): which check passes and which doesn't."""
    cfg = detector.cfg
    if not cfg.REQUIRE_CROSS:
        return
    s = ui_scale(frame)
    if paused:
        lines = [("SHOULDERS NOT VISIBLE - DETECTION PAUSED", False)]
    elif turned:
        lines = [("TURNED AWAY - DETECTION PAUSED", False)]
    elif not detector.cross_debug:
        lines = [("NO WRIST VISIBLE", False)]
    else:
        lines = []
        for arm, (side, drop, speed) in sorted(detector.cross_debug.items(), reverse=True):
            ok = (
                side <= cfg.CROSS_LINE
                and drop <= cfg.CROSS_MAX_DROP
                and speed >= detector.threshold
            )
            lines.append(
                (
                    f"{arm.upper()} WRIST  CENTRE {side:+.2f} (<= {cfg.CROSS_LINE:.2f})  "
                    f"DROP {drop:+.2f} (<= {cfg.CROSS_MAX_DROP:.2f})  "
                    f"SPEED {speed:.1f} (>= {detector.threshold:.1f})",
                    ok,
                )
            )
    m = round(config.CHIP_MARGIN_PX * s)
    y = round(110 * s)
    for text, ok in lines:
        _, h = draw_chip(frame, m, y, text, TEAL if ok else AMBER, s)
        y += h + round(config.CHIP_GAP_PX * s)
