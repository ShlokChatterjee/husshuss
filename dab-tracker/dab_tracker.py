"""Dab Tracker: swipe an arm fast across your body to trigger a HUSS sound and pop.

Run: python dab_tracker.py   (Q or Esc quits)
"""

from __future__ import annotations

import argparse
import sys
import time

import cv2

import config
import tracking  # sets the MediaPipe log level before mediapipe is imported
from audio import AudioBank
from detector import Detector
from effects import PopManager, ensure_font
from hud import bgr, draw_debug, draw_hand_box, draw_hud


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Dab Tracker webcam toy")
    p.add_argument("--camera", type=int, default=config.CAMERA_INDEX, help="webcam index")
    p.add_argument(
        "--max-seconds",
        type=float,
        default=None,
        help="quit automatically after this many seconds (for smoke tests)",
    )
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    audio = AudioBank()  # mixer starts before the camera for low latency
    audio.load()
    models = tracking.ensure_models()
    font = ensure_font()
    cap = tracking.open_camera(args.camera)
    tracker = tracking.Tracker(models)
    detector = Detector()
    pops = None
    print("Step back so your upper body and arms are in view. Press Q or Escape to quit.")

    cv2.namedWindow(config.WINDOW_TITLE, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(config.WINDOW_TITLE, config.FRAME_WIDTH, config.FRAME_HEIGHT)
    start = last = time.monotonic()
    fps, failures, debug = 0.0, 0, False
    trail_colors = {"left": bgr(config.LEFT_HAND_COLOR), "right": bgr(config.RIGHT_HAND_COLOR)}
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                failures += 1
                if failures >= config.CAMERA_READ_FAILURES:
                    tracking.camera_fail(args.camera)
                continue
            failures = 0
            if config.MIRROR:
                frame = cv2.flip(frame, 1)
            fh, fw = frame.shape[:2]
            if pops is None:
                pops = PopManager(fw, font)

            now = time.monotonic()
            res = tracker.process(frame, time.monotonic_ns() // 1_000_000)
            result = detector.update(now, res.shoulders, res.wrists)
            for trig in result.triggers:
                audio.play(dab=trig.merged)
                count = config.POPS_PER_DAB - 1 if trig.merged else 1
                for _ in range(count):
                    pops.spawn(trig.x, trig.y, trig.direction, now, fw, fh)

            for label, box in res.hands:
                draw_hand_box(frame, box, label)
            pops.draw(frame, now)
            if debug:
                trails = [(trail_colors[a], detector.wrist_trail(a)) for a in ("left", "right")]
                draw_debug(frame, res.pose_points, trails)
            dt = now - last
            last = now
            if dt > 0:
                fps = 1 / dt if fps == 0 else fps + config.FPS_EMA_ALPHA * (1 / dt - fps)
            draw_hud(
                frame,
                dabs=detector.dabs,
                halves=detector.halves,
                best=detector.best,
                fps=fps,
                meter=detector.meter,
                threshold=detector.threshold,
                cooldown=detector.cooling_down(now),
                muted=audio.muted,
                banner=result.paused,
            )
            cv2.imshow(config.WINDOW_TITLE, frame)
            for line in result.logs:
                print(line, flush=True)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            if key in (ord("r"), ord("R")):
                detector.reset_counters()
                pops.clear()
                print("Counters reset.")
            elif key in (ord("m"), ord("M")):
                print("Muted." if audio.toggle_mute() else "Unmuted.")
            elif key in (ord("+"), ord("=")):
                detector.threshold += config.THRESHOLD_STEP
                print(f"Threshold: {detector.threshold:.1f} shoulders/s")
            elif key in (ord("-"), ord("_")):
                detector.threshold = max(
                    config.THRESHOLD_STEP, detector.threshold - config.THRESHOLD_STEP
                )
                print(f"Threshold: {detector.threshold:.1f} shoulders/s")
            elif key in (ord("d"), ord("D")):
                debug = not debug
            if cv2.getWindowProperty(config.WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                break
            if args.max_seconds is not None and now - start >= args.max_seconds:
                print(f"Stopping after {args.max_seconds:g} s (--max-seconds).")
                break
    except KeyboardInterrupt:
        pass
    finally:
        for line in detector.flush(time.monotonic()):
            print(line)
        cap.release()
        tracker.close()
        audio.close()
        cv2.destroyAllWindows()
        print(
            f"Session: {detector.dabs} dabs / {detector.halves} half dabs / "
            f"best {detector.best:.1f} shoulders/s"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
