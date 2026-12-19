"""HUSS pops: font download, cached RGBA sprites, spawning and animation."""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config


def ensure_font(path: Path = config.POP_FONT) -> Path | None:
    """Download Fredoka (SIL OFL) on first run. Returns None if it can't be had."""
    if path.exists():
        return path
    from tracking import download

    print("Downloading the Fredoka font (SIL Open Font License) ...")
    if download(config.POP_FONT_URL, path):
        download(config.POP_FONT_LICENSE_URL, path.parent / "OFL.txt")
        return path
    print(
        f"Could not download the pop font. Pops will use a plain default font.\n"
        f"  For the proper look, save {config.POP_FONT_URL}\n  as {path}",
        file=sys.stderr,
    )
    return None


def load_font(path: Path | None, size: int):
    if path is not None:
        try:
            font = ImageFont.truetype(str(path), size)
            try:  # the Google Fonts file is variable; pick the Bold weight
                axes = font.get_variation_axes()
                values = []
                for axis in axes:
                    name = axis.get("name", b"")
                    name = name.decode() if isinstance(name, bytes) else str(name)
                    values.append(config.POP_FONT_WEIGHT if "eight" in name else axis["default"])
                font.set_variation_by_axes(values)
            except Exception:
                pass  # static font or no variation support: use as is
            return font
        except OSError as exc:
            print(f"Could not load {path}: {exc}. Using the default font.", file=sys.stderr)
    return ImageFont.load_default(size)


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def render_sprite(word: str, font, fill_hex: str, stroke: int) -> np.ndarray:
    """Outlined word as a BGRA uint8 array."""
    fill = _rgb(fill_hex)
    stroke_fill = tuple(round(c * config.POP_STROKE_SHADE) for c in fill)
    x0, y0, x1, y1 = font.getbbox(word, stroke_width=stroke)
    pad = stroke + 4
    img = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(img).text(
        (pad - x0, pad - y0),
        word,
        font=font,
        fill=(*fill, 255),
        stroke_width=stroke,
        stroke_fill=(*stroke_fill, 255),
    )
    rgba = np.asarray(img)
    return np.ascontiguousarray(rgba[:, :, [2, 1, 0, 3]])


def _rotated_size(w: float, h: float, angle_deg: float) -> tuple[float, float]:
    a = math.radians(angle_deg)
    c, s = abs(math.cos(a)), abs(math.sin(a))
    return w * c + h * s, w * s + h * c


def pop_scale(age: float) -> float:
    if age < config.POP_GROW_S:
        p = age / config.POP_GROW_S
        ease = 1 - (1 - p) ** 3
        return config.POP_START_SCALE + (config.POP_PEAK_SCALE - config.POP_START_SCALE) * ease
    if age < config.POP_SETTLE_S:
        p = (age - config.POP_GROW_S) / (config.POP_SETTLE_S - config.POP_GROW_S)
        return config.POP_PEAK_SCALE + (1.0 - config.POP_PEAK_SCALE) * p
    return 1.0


def pop_opacity(age: float) -> float:
    if age <= config.POP_FADE_START_S:
        return 1.0
    return max(
        0.0, 1 - (age - config.POP_FADE_START_S) / (config.POP_LIFE_S - config.POP_FADE_START_S)
    )


@dataclass
class Pop:
    color: int  # index into the sprite cache
    x: float  # centre at spawn
    y: float
    angle: float
    t0: float


def blend_bgra(frame: np.ndarray, sprite: np.ndarray, x: int, y: int, opacity: float) -> None:
    """Alpha-blend a BGRA sprite with its top-left at (x, y), clipped to the frame."""
    fh, fw = frame.shape[:2]
    sh, sw = sprite.shape[:2]
    fx0, fy0, fx1, fy1 = max(0, x), max(0, y), min(fw, x + sw), min(fh, y + sh)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    src = sprite[fy0 - y : fy1 - y, fx0 - x : fx1 - x]
    a = src[:, :, 3:4].astype(np.uint16)
    if opacity < 1.0:
        a = (a * round(opacity * 255)) // 255
    dst = frame[fy0:fy1, fx0:fx1]
    out = (src[:, :, :3].astype(np.uint16) * a + dst.astype(np.uint16) * (255 - a) + 127) // 255
    dst[:] = out.astype(np.uint8)


class PopManager:
    def __init__(self, frame_w: int, font_path: Path | None, rng: random.Random | None = None):
        self.s = frame_w / 1280
        self.rng = rng or random.Random()
        size = round(config.POP_FONT_SIZE * self.s * config.POP_PEAK_SCALE)
        font = load_font(font_path, size)
        stroke = max(1, round(config.POP_STROKE_PX * self.s * config.POP_PEAK_SCALE))
        # Sprites are rendered at peak scale so animation only ever scales down.
        self.sprites = [render_sprite(config.POP_WORD, font, c, stroke) for c in config.POP_COLORS]
        self.pops: list[Pop] = []
        self._last_color = -1

    def _next_color(self) -> int:
        choices = [i for i in range(len(self.sprites)) if i != self._last_color] or [0]
        self._last_color = self.rng.choice(choices)
        return self._last_color

    def spawn(self, x: float, y: float, direction: str, t: float, frame_w: int, frame_h: int):
        s, rng = self.s, self.rng
        color = self._next_color()
        angle = rng.uniform(-config.POP_TILT_DEG, config.POP_TILT_DEG)
        sign = 1 if direction == "right" else -1
        x += sign * rng.uniform(config.POP_PUSH_MIN_PX, config.POP_PUSH_MAX_PX) * s
        x += rng.uniform(-config.POP_JITTER_PX, config.POP_JITTER_PX) * s
        y += rng.uniform(-config.POP_JITTER_PX, config.POP_JITTER_PX) * s
        sh, sw = self.sprites[color].shape[:2]
        rw, rh = _rotated_size(sw, sh, angle)
        hw, hh = rw / 2, rh / 2
        drift = config.POP_DRIFT_PX * s
        x = min(max(x, hw), frame_w - hw)
        y = min(max(y, hh + drift), frame_h - hh)
        self.pops.append(Pop(color, x, y, angle, t))
        if len(self.pops) > config.POP_MAX:
            self.pops.pop(0)

    def draw(self, frame: np.ndarray, t: float) -> None:
        self.pops = [p for p in self.pops if t - p.t0 < config.POP_LIFE_S]
        for p in self.pops:
            age = t - p.t0
            k = pop_scale(age) / config.POP_PEAK_SCALE
            sprite = self.sprites[p.color]
            sh, sw = sprite.shape[:2]
            ow, oh = _rotated_size(sw * k, sh * k, p.angle)
            ow, oh = math.ceil(ow) + 2, math.ceil(oh) + 2
            M = cv2.getRotationMatrix2D((sw / 2, sh / 2), p.angle, k)
            M[0, 2] += ow / 2 - sw / 2
            M[1, 2] += oh / 2 - sh / 2
            warped = cv2.warpAffine(
                sprite,
                M,
                (ow, oh),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(0, 0, 0, 0),
            )
            cy = p.y - config.POP_DRIFT_PX * self.s * (age / config.POP_LIFE_S)
            blend_bgra(frame, warped, round(p.x - ow / 2), round(cy - oh / 2), pop_opacity(age))

    def clear(self) -> None:
        self.pops.clear()
