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

Stand 1.5 to 2 m back with your upper body and both arms in view. Only the **crossing-hands**
move counts: swing your arms in fast so your hands meet or cross in front of you (an X), anywhere
from face to chest height. A count fires the moment the hands cross, if an arm was moving fast
inward just before. One fast arm is a **half dab**; both arms fast is a full **DAB** (three pops,
louder). Swinging out, uncrossing, slow crossing and crossing down at your waist don't count. Set
`REQUIRE_CROSS = False` in `config.py` to count any fast sideways swipe instead.

Tuned for the Huss Huss dance: crossing your arms on each "huss" counts once, however long you
hold it (pull your hands apart before the next one). The other parts of the routine don't count:
open-and-drop arm swings, the tuck bounce, high hand / low hand swaps, and turning your back to
the camera (detection pauses while you're turned, so coming back round with your hands together
doesn't fire either). Fast prayer hands at the face do count, since the hands meet.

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
3. Crossing mode: press D and watch the readout while you cross. Whichever line stays amber is
   the one to loosen: `CROSS_SPEED_THRESHOLD` (3.5, or use + / -), `CROSS_MAX_GAP` (0.25) or
   `CROSS_MAX_DROP` (0.8).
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
