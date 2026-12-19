# Dab Tracker

A desktop webcam toy: swipe an arm fast across your body and the app plays a sound and slaps a
big cartoon **HUSS** on screen near your hand. Everything runs locally; the only network use is
the one-time download of the MediaPipe models and the Fredoka font.

![HUD preview](docs/preview.png)

## Setup

Python 3.11 to 3.13 (tested on 3.13). MediaPipe has no wheels for Intel Macs.

```bash
cd dab-tracker
python -m venv .venv            # Windows: py -3.13 -m venv .venv
.venv/Scripts/activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python dab_tracker.py              # Q or Esc quits
python dab_tracker.py --camera 1   # another webcam
python dab_tracker.py --max-seconds 5   # quit on its own (smoke test)
python dab_tracker.py --record me.mp4   # also save the raw camera feed
python dab_tracker.py --video me.mp4    # replay a recording instead of the camera
```

First run downloads `hand_landmarker.task` and `pose_landmarker_lite.task` into `models/`, and
Fredoka Bold (SIL Open Font License) into `assets/fonts/` if it is missing.

Sit or stand with your upper body and both arms in view. Only the **Huss Huss arm cross**
counts: sweep one arm fast across your chest so the wrist reaches the centre line of your body,
anywhere from chest to face height. Each arm counts on its own, so the usual routine (right arm
across, back out, left arm across, back out) counts every "huss". Both arms within 0.3 s make a
full **DAB** (three pops, louder). Each crossing counts once, however long you hold it: the wrist
has to come back out to its own side before that arm can count again.

These don't count: swinging out, slow moves, swings down at your waist, the tuck bounce, high
hand / low hand swaps, and turns (detection pauses while you're turned away from the camera).
Set `REQUIRE_CROSS = False` in `config.py` to count any fast sideways swipe instead.

| Key | Action |
| --- | --- |
| Q / Esc | Quit (prints a session summary) |
| R | Reset counters |
| M | Mute / unmute (status chip shows MUTED) |
| + / - | Raise / lower the speed threshold by 0.5 (printed) |
| D | Debug overlay: pose landmarks, wrist trails, and a live crossing readout (amber = the check that is failing) |

## Sound

No audio ships with the app. By default it plays `audio/huss.mp3` (git-ignored; set `SOUND_FILE` in `config.py` to change it). If that file is missing, drop clips you have the rights to into `assets/sounds/`:

- several files (.wav, .ogg, .mp3): each file is one clip;
- exactly one file: it is split on silence into clips (gaps of 120 ms or more);
- nothing: a synthesized whoosh plays instead.

## Tuning

Every value that affects feel lives in `config.py`. Tune in this order:

1. `SPEED_THRESHOLD` (default 5.0 shoulders/s). Use + / - live while swiping, then write the
   value you like into `config.py`. Real swipes in the original recording logged 5.2 to 9.3.
2. `COOLDOWN_S` if one swipe fires twice.
3. Crossing mode: press D and watch the readout while you cross. Each wrist's line turns teal
   when all three checks pass; if a real cross stays amber, loosen the failing number:
   `CROSS_SPEED_THRESHOLD` (2.5, or use + / -), `CROSS_LINE` (0.15; raise it if your wrist stops
   just short of the centre) or `CROSS_MAX_DROP` (0.8). Raise the threshold with + if moves you
   didn't mean to count start firing.
4. `MIN_TRAVEL` if short flicks fire. Note: with the ~100 ms speed window, `MIN_TRAVEL = 0.6`
   means a swipe needs at least about 6 shoulders/s to fire. If swipes just over the threshold
   don't fire, lower `MIN_TRAVEL` to 0.5.

Speed is measured in shoulder-widths per second, so it works close or far. The m/s figure in the
log assumes 0.33 m shoulders (`SHOULDER_WIDTH_M`) and is only for fun.

## Troubleshooting

- **"Could not open camera"**: the app prints the fix for your OS and exits with code 1.
  Windows: Settings > Privacy & security > Camera, allow desktop apps. macOS: System Settings >
  Privacy & Security > Camera, allow your terminal or IDE. Also close other apps using the
  camera, or try another `CAMERA_INDEX`.
- **Model download fails**: the app prints both URLs and where to save them (`models/`).
- **Left/Right tags reversed**: flip `SWAP_HAND_LABELS` in `config.py` (it is `True` by default,
  because the tags came out reversed on the Windows webcam this was tested on).
- **Pops appear near the wrong hand**: set `SWAP_WRISTS = True` in `config.py`.
- **Pops look like a plain font**: the Fredoka download failed; save the URL printed at startup
  as `assets/fonts/Fredoka-Bold.ttf`.
- **Harmless log lines** you can ignore: `Created TensorFlow Lite XNNPACK delegate for CPU`,
  `Using NORM_RECT without IMAGE_DIMENSIONS ...`, LiteRT `INFO`/`Sparsity tensors` lines, and the
  macOS Continuity Camera warning.

## Development

```bash
pytest                      # detector and audio-splitting tests, no camera needed
ruff check . && ruff format --check .
python tools/render_preview.py   # redraws docs/preview.png without a camera
```

`detector.py` is pure logic (no OpenCV or MediaPipe) so it is unit-tested with synthetic wrist
tracks. Build order and the acceptance checklist are in `docs/`.

## Mobile / browser version

`web/` is a static browser port (no build step) that runs on phones: MediaPipe Tasks for Web
(hand + pose lite, GPU with CPU fallback), the same Huss Huss cross detection and tunables
(`web/config.js` mirrors `config.py`), canvas HUD and pops, and Web Audio sound. Nothing is
uploaded; models load from Google's CDN on first start.

```bash
cd dab-tracker/web
python -m http.server 8000      # then open http://localhost:8000 and tap Start
node --test tests/detector.test.mjs
```

- **Phones need HTTPS** for the camera. Use GitHub Pages (`.github/workflows/pages.yml` deploys
  `dab-tracker/web` on every push to `main`; enable Pages > Source: GitHub Actions once), or a
  tunnel such as `cloudflared tunnel --url http://localhost:8000`.
- **Supported:** iOS Safari 16+, Android Chrome; desktop Chrome, Edge, Firefox, Safari.
- **Controls:** Reset, Mute, threshold − / +, Debug, Flip (front/back camera), Sound (pick a
  clip). Keys still work on desktop: R, M, + / −, D, C.
- **Sound:** put a clip at `web/sounds/huss.mp3` (git-ignored, so it isn't published unless you
  commit it), or tap Sound to pick one; otherwise a synthesized whoosh plays.
