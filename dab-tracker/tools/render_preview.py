"""Render a synthetic 1280x720 HUD preview (no camera) to docs/preview.png.

Shows both hand boxes, 3 pops at different animation stages, every HUD chip, the meter above
the threshold and the status chip in COOLDOWN, so the visuals can be reviewed without a webcam.
"""

import random
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from effects import PopManager, ensure_font  # noqa: E402
from hud import draw_hand_box, draw_hud  # noqa: E402


def gradient(w: int, h: int) -> np.ndarray:
    ys = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xs = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    top, bottom = np.array([58, 40, 34], np.float32), np.array([20, 14, 12], np.float32)
    mix = np.clip(ys * 0.8 + xs * 0.2, 0, 1)[:, :, None]
    return (top * (1 - mix) + bottom * mix).astype(np.uint8)


def main() -> Path:
    w, h = config.FRAME_WIDTH, config.FRAME_HEIGHT
    frame = gradient(w, h)
    draw_hand_box(frame, (250, 230, 420, 420), "Left")
    draw_hand_box(frame, (850, 210, 1030, 410), "Right")

    pops = PopManager(w, ensure_font(), random.Random(3))
    now = 10.0
    for age, (x, y, d) in zip(
        (0.07, 0.3, 0.72),
        ((960, 300, "right"), (330, 330, "left"), (640, 470, "right")),
        strict=True,
    ):
        pops.spawn(x, y, d, now - age, w, h)
    pops.draw(frame, now)

    draw_hud(
        frame,
        dabs=1,
        halves=3,
        best=7.8,
        fps=21.2,
        meter=6.4,
        threshold=config.SPEED_THRESHOLD,
        cooldown=True,
        muted=False,
        banner=False,
    )
    out = ROOT / "docs" / "preview.png"
    out.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(out), frame)
    print(f"Wrote {out}")
    return out


if __name__ == "__main__":
    main()
