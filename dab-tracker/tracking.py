"""Camera setup, model download and loading, and landmark extraction."""

from __future__ import annotations

import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

# Quieten MediaPipe/TFLite startup chatter; must be set before mediapipe is imported.
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import cv2  # noqa: E402

import config  # noqa: E402

DOWNLOAD_TIMEOUT_S = 30


def camera_fix_message(index: int) -> str:
    if sys.platform == "darwin":
        fix = (
            "macOS: open System Settings > Privacy & Security > Camera and allow your "
            "terminal or IDE, then restart it."
        )
    elif sys.platform.startswith("win"):
        fix = (
            "Windows: open Settings > Privacy & security > Camera and turn on 'Camera access' "
            "and 'Let desktop apps access your camera'. Close other apps using the camera "
            "(Teams, Zoom, browser tabs)."
        )
    else:
        fix = (
            "Linux: check that /dev/video* exists and your user is in the 'video' group "
            "(sudo usermod -aG video $USER, then log out and in)."
        )
    return (
        f"Could not open camera {index}.\n{fix}\n"
        f"If you have more than one camera, try another CAMERA_INDEX in config.py."
    )


def camera_fail(index: int) -> None:
    print(camera_fix_message(index), file=sys.stderr)
    sys.exit(1)


def open_camera(index: int = config.CAMERA_INDEX) -> cv2.VideoCapture:
    """Open the webcam at the configured size, or print the fix-it message and exit 1."""
    backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
    cap = cv2.VideoCapture(index, backend)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
        ok, _ = cap.read()
        if ok:
            return cap
    cap.release()
    camera_fail(index)


def download(url: str, dest: Path) -> bool:
    """Download url to dest atomically. Returns False on any failure."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "dab-tracker"})
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT_S) as resp:
            tmp.write_bytes(resp.read())
        tmp.replace(dest)
        return True
    except Exception as exc:  # network, HTTP, disk
        print(f"Download failed for {url}: {exc}", file=sys.stderr)
        tmp.unlink(missing_ok=True)
        return False


MODELS = {
    "hand_landmarker.task": config.HAND_MODEL_URL,
    "pose_landmarker_lite.task": config.POSE_MODEL_URL,
}


def ensure_models() -> dict[str, Path]:
    """Download missing model files to models/. On failure print the URLs and exit 1."""
    paths, missing = {}, []
    for name, url in MODELS.items():
        path = config.MODEL_DIR / name
        if not path.exists():
            print(f"Downloading {name} ...")
            if not download(url, path):
                missing.append((name, url))
        paths[name] = path
    if missing:
        print(
            "\nCould not download the MediaPipe model files. Download them by hand:",
            file=sys.stderr,
        )
        for name, url in missing:
            print(f"  {url}\n    -> save as {config.MODEL_DIR / name}", file=sys.stderr)
        sys.exit(1)
    return paths


@dataclass
class TrackResult:
    hands: list[tuple[str, tuple[int, int, int, int]]]  # ("Left"/"Right", (x0, y0, x1, y1))
    shoulders: tuple[tuple[float, float, float], tuple[float, float, float]] | None
    wrists: dict[str, tuple[float, float, float] | None]  # keyed by the user's real side
    pose_points: list[tuple[float, float, float]]  # all pose landmarks in px, for debug


def hand_box(points, frame_w: int, frame_h: int) -> tuple[int, int, int, int]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w = max((x1 - x0) * (1 + 2 * config.HAND_BOX_PAD), config.HAND_BOX_MIN_PX)
    h = max((y1 - y0) * (1 + 2 * config.HAND_BOX_PAD), config.HAND_BOX_MIN_PX)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return (
        int(max(0, cx - w / 2)),
        int(max(0, cy - h / 2)),
        int(min(frame_w - 1, cx + w / 2)),
        int(min(frame_h - 1, cy + h / 2)),
    )


class Tracker:
    """Runs the Hand and Pose Landmarkers (Tasks API, VIDEO mode) on each frame."""

    def __init__(self, model_paths: dict[str, Path]):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self._mp = mp
        mode = vision.RunningMode.VIDEO
        self.hands = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(model_paths["hand_landmarker.task"])),
                running_mode=mode,
                num_hands=config.MAX_HANDS,
            )
        )
        self.pose = vision.PoseLandmarker.create_from_options(
            vision.PoseLandmarkerOptions(
                base_options=BaseOptions(
                    model_asset_path=str(model_paths["pose_landmarker_lite.task"])
                ),
                running_mode=mode,
                num_poses=config.NUM_POSES,
            )
        )
        self._last_ts = -1
        # The two models run side by side: the frame costs the slower one, not the sum.
        self._pool = ThreadPoolExecutor(max_workers=1)

    def process(self, frame_bgr, t_ms: int) -> TrackResult:
        h, w = frame_bgr.shape[:2]
        scale = config.INFERENCE_WIDTH / w
        small = cv2.resize(frame_bgr, (config.INFERENCE_WIDTH, round(h * scale)))
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        ts = max(t_ms, self._last_ts + 1)  # timestamps must strictly increase
        self._last_ts = ts
        hand_job = self._pool.submit(self.hands.detect_for_video, image, ts)
        pose_res = self.pose.detect_for_video(image, ts)
        hand_res = hand_job.result()

        hands = []
        for i, lms in enumerate(hand_res.hand_landmarks):
            label = hand_res.handedness[i][0].category_name  # matches the user's hand after flip
            if config.SWAP_HAND_LABELS:
                label = "Left" if label == "Right" else "Right"
            hands.append((label, hand_box([(p.x * w, p.y * h) for p in lms], w, h)))

        shoulders, wrists, points = None, {"right": None, "left": None}, []
        if pose_res.pose_landmarks:
            lms = pose_res.pose_landmarks[0]
            points = [(p.x * w, p.y * h, p.visibility or 0.0) for p in lms]
            a, b = config.SHOULDER_INDICES
            index = dict(config.WRIST_INDEX)
            if config.SWAP_WRISTS:
                index = {"right": index["left"], "left": index["right"]}
                a, b = b, a
            # Ordered (right arm's shoulder, left arm's shoulder) to match the wrists.
            shoulders = (points[a], points[b])
            wrists = {arm: points[i] for arm, i in index.items()}
        return TrackResult(hands, shoulders, wrists, points)

    def close(self) -> None:
        self._pool.shutdown(wait=True)
        self.hands.close()
        self.pose.close()
