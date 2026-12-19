# Dab Tracker: build milestones

Dec 18, 2026 · companion to `Dab Tracker PRD.md` (the "Build milestones" section it refers to)

Work through these in order. After each one, run `python dab_tracker.py` (and `pytest` from M3 on)
and check the "done when" line before moving on. Every tunable goes in `config.py` from the
milestone that first uses it.

| # | Milestone | Files | Covers | Done when |
| --- | --- | --- | --- | --- |
| M1 | Camera + mirrored window | `dab_tracker.py`, `config.py`, `tracking.py` (camera part), `requirements.txt` | T1, R1, C1 (Q/Esc only) | A window titled "Dab Tracking" shows the mirrored feed at 1280x720 (raising your right hand moves the right side of the image); Q/Esc closes it and frees the camera; with the camera blocked or a bad `CAMERA_INDEX` the app prints the OS-specific fix and exits with code 1. |
| M2 | MediaPipe models + hand boxes + pose | `tracking.py`, `hud.py` (`draw_hand_box`) | T2, T3, R2, F3 (hand boxes) | First run downloads both `.task` files into `models/` (or prints both URLs and the target folder if offline); a teal "Left" box follows your real left hand and a lavender "Right" box your real right hand; FPS printed or shown is above 20. |
| M3 | `detector.py` + unit tests | `detector.py`, `tests/test_detector.py` | T4, D1, D2, D3, D4, R3 (logic) | `pytest` passes with synthetic wrist tracks covering: fast swipe fires once, slow move never fires, short travel / mostly-vertical move rejected, cooldown blocks a second fire, peak speed reported not trigger speed, BEST updates, two arms same direction within 0.3 s merge to one DAB, opposite directions don't merge, low shoulder visibility pauses detection, a wrist dropping out clears its history and the meter falls to 0. `detector.py` imports no cv2/mediapipe. |
| M4 | HUD + live detection wired in | `hud.py`, `dab_tracker.py` | F3, F4, T4 (banner), D1-D3 (live), R3 (live) | All chips match the visual spec (title, score, FPS, meter with threshold tick, status READY/COOLDOWN); STEP BACK banner shows when shoulders leave the frame; a real swipe bumps HALF, updates BEST and prints `HALF DAB! right swipe / 5.2 shoulders/s / ~1.6 m/s` in that exact format. |
| M5 | HUSS pops | `effects.py`, `assets/fonts/Fredoka-Bold.ttf` | F2 | Each swipe spawns a bubbly outlined HUSS near the wrist (pushed in the swipe direction, random tilt, colour never repeated twice in a row) that pops, drifts up and fades in 0.9 s; a full DAB spawns 3; never more than 12 alive; FPS still above 20 with pops on screen. |
| M6 | Audio | `audio.py` | F1, F4 (DAB line), D4 (louder replay) | `Loaded N sounds from <file>.` printed at start; one file is split on silence into clips; each swipe plays a clip (never the same one twice in a row) that starts with no noticeable lag and overlaps up to 8; empty `assets/sounds/` falls back to a synthesised whoosh with a hint; a full DAB plays at volume 1.0. |
| M7 | Controls, reliability, README | `dab_tracker.py`, `README.md`, `.gitignore` | C1, C2, C3, R1-R3 (final pass), goals 5-6 | R resets, M mutes (status shows MUTED), +/- change the threshold by 0.5 and print it, D toggles the landmark/trail overlay; exit prints the session summary; a grep finds no feel-affecting numbers outside `config.py`; README covers install, run, tuning, troubleshooting (camera permission, models, handedness/`SWAP_SIDES`, harmless log lines); `docs/acceptance-checklist.md` walked through. |

## Parallel work

M3 depends only on `config.py` and can be built alongside M1-M2. M5 (sprite cache) and M6
(sound loading/splitting) can also be built in parallel once M4's loop exists; both only need
a hook in `dab_tracker.py` on trigger events.
