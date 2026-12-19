# Dab Tracker PRD

Dec 18, 2026 · @Shlok

## How to use this PRD

Give this whole document to an AI coding agent (Claude Code, Cursor, Codex) and paste the prompt below. It is written so the agent can build the app start to finish without asking you anything.

```text
Read this PRD in full. Build the app it describes in a new folder called dab-tracker.
Work through the Build milestones in order. After each milestone, run the app and
confirm it works before moving on. Put every value marked "tunable" in config.py
instead of hard-coding it. When you finish, go through the Acceptance checklist item
by item and tell me which ones pass. If the camera or a model file fails to load,
print a clear fix-it message instead of crashing.
```

What you supply: a laptop webcam, about 5 seconds of audio for the pop sound (any .mp3 or .wav you have the rights to), and a few minutes standing in front of the camera to tune the speed threshold.

Everything in this PRD comes from a 7-second screen recording of the original app. Where the recording didn’t show a behaviour, the spec says so and picks a sensible default.

## Overview

Dab Tracker is a desktop webcam toy: swipe an arm fast across your body and the app plays a sound and slaps a big cartoon word (“HUSS”) on screen near your hand. It runs locally in Python, with no internet or account needed after setup.

The inspiration recording shows these pieces working together:

- **Live mirrored webcam feed** in a window titled “Dab Tracking”, running at roughly 15 to 21 FPS on a MacBook.
- **Hand tracking**: each hand gets a corner-bracket box with a small “Left” or “Right” tag. Left is teal, Right is lavender.
- **Swipe detection**: a fast sideways wrist swipe counts as a “half dab”. Speed is measured in shoulder-widths per second, so it works whether you stand close or far.
- **Reward on every swipe**: one of six “HUSS” sound clips plays, and a bubbly outlined “HUSS” pops up near the hand in a random colour and tilt, then fades.
- **HUD**: a title chip, a score chip (DABS / HALF / BEST speed), an FPS chip, a wrist-speed meter with a threshold tick, and a status chip (“READY / Q TO EXIT”).
- **Terminal log**: one line per swipe, e.g. `HALF DAB! right swipe / 5.2 shoulders/s / ~1.6 m/s`.

The build target is a faithful recreation of that app, with the word, sound, colours and thresholds all swappable from one config file.

## Goals and non-goals

The app succeeds when a fast arm swipe reliably triggers a sound and a pop within about 100 ms, and slow or ordinary movement never does.

**Goals**

1. Detect fast horizontal wrist swipes from either arm in real time from a single laptop webcam.
2. Reward each swipe instantly with sound, a visual pop and a counter bump, so it feels like a game.
3. Match the look of the original: dark translucent HUD chips, corner-bracket hand boxes, bubbly outlined pop text.
4. Stay above 20 FPS on a 2020-or-newer laptop with no GPU setup.
5. Make every number that affects feel (threshold, cooldown, colours, word, sound) tunable in `config.py`.
6. Run on macOS, Windows and Linux.

**Non-goals**

- No mobile app, web version or multiplayer (see Stretch goals).
- No accounts, cloud services, analytics or saved history beyond the current session.
- No training custom ML models; use Google MediaPipe’s pre-trained hand and pose models as-is.
- No exact physical speed. The m/s figure is an estimate for fun, not a measurement.

## User experience walkthrough

A session takes under a minute to start: run one command, step back, swipe. Steps marked *(inferred)* weren’t visible in the recording.

1. The user runs `python dab_tracker.py`. The terminal prints `Loaded 6 sounds from HUSSHUSS.mp3.` and `Step back so your upper body and arms are in view. Press Q or Escape to quit.`
2. A window titled **Dab Tracking** opens showing the mirrored webcam feed. The score chip reads `DABS 00 / HALF 00 / BEST 0.0 SHOULDERS/S`.
3. If the shoulders aren’t visible, a centred banner reads `STEP BACK - SHOW YOUR SHOULDERS` until they are. *(inferred)*
4. The user raises both hands. A teal box tagged **Left** and a lavender box tagged **Right** follow the user’s real left and right hands, as seen in the mirror.
5. As either arm moves, the wrist-speed meter fills live with the faster wrist’s speed. It is green below the threshold and amber at or above it.
6. The user swipes one arm sideways, fast. Within about 100 ms a HUSS sound plays, a HUSS word pops near that hand, HALF goes up by one, BEST updates if this was the fastest swipe, and the terminal logs the swipe. The status chip shows `COOLDOWN` for about 0.35 s, then returns to `READY`. *(cooldown chip inferred)*
7. If both arms swipe the same way within 0.3 s of each other, it counts as one full **DAB** instead of two halves: DABS goes up, three pops burst out, and the sound plays louder. *(inferred; the recording only shows half dabs)*
8. Q or Esc closes the window. The terminal prints a one-line session summary: total dabs, half dabs and best speed. *(inferred)*

## Functional requirements

Eighteen requirements make the first version; 14 are Must. IDs are grouped by area: T tracking, D detection, F feedback, C controls, R reliability.

| ID | Requirement | Priority |
| --- | --- | --- |
| T1 | Open the webcam (index from config, default 0) at 1280x720. Flip each frame horizontally before inference and display, so the view acts like a mirror. | Must |
| T2 | Run MediaPipe Hand Landmarker (max 2 hands) and Pose Landmarker (1 person) on every frame in VIDEO running mode, with strictly increasing timestamps in ms. | Must |
| T3 | Label each hand box Left or Right from the user’s point of view: the user’s real right hand must show “Right”. See the handedness note in the algorithm section. | Must |
| T4 | Each frame, compute shoulder width in pixels from pose landmarks 11 and 12, smoothed with an EMA. If either shoulder’s visibility is below 0.5, show the STEP BACK banner and pause detection. | Must |
| D1 | For each wrist (pose landmarks 15 and 16), compute horizontal speed in shoulder-widths per second over a sliding window of about 100 ms. | Must |
| D2 | Fire a half dab when a wrist’s speed reaches the threshold (default 5.0 shoulders/s), it has moved at least 0.6 shoulder-widths sideways in the window, and the motion is mostly horizontal. Each arm then waits out a 0.35 s cooldown. | Must |
| D3 | Report each swipe’s peak speed during the swipe, not the speed on the trigger frame. Update BEST when it is a new high. | Must |
| D4 | If both arms fire in the same direction within 0.3 s, merge them into one full DAB instead of two half dabs. | Should |
| F1 | On every half dab, play a random clip from the sound bank. Clips may overlap, up to 8 at once. | Must |
| F2 | On every half dab, spawn one HUSS pop near the swiping wrist (three pops for a full DAB), styled per the visual spec. | Must |
| F3 | Draw the HUD chips, wrist-speed meter and hand boxes exactly as the visual spec describes. | Must |
| F4 | Print one terminal line per event in this exact format: `HALF DAB! right swipe / 5.2 shoulders/s / ~1.6 m/s` (or `DAB! ...` for a full dab). | Must |
| C1 | Q or Esc quits cleanly, releasing the camera and audio. | Must |
| C2 | Extra keys: R resets counters, M mutes, + and - change the threshold by 0.5 (printed to terminal), D toggles a debug overlay of landmarks and wrist trails. | Should |
| C3 | Print a one-line session summary on exit. | Could |
| R1 | If the camera won’t open, print the OS-specific fix (macOS: allow the terminal or IDE in System Settings > Privacy & Security > Camera) and exit with code 1. | Must |
| R2 | Download missing model files to `models/` on first run. If that fails, print the exact URLs and where to save them. | Should |
| R3 | Keep running when a hand or the whole body drops out of view; the meter uses whichever wrist is visible and falls to zero when neither is. | Must |

## Detection algorithm

A swipe is a wrist moving sideways faster than 5 shoulder-widths per second. Dividing by shoulder width makes the threshold the same whether the user stands 1 m or 3 m from the camera. In the recording, real swipes logged between 5.2 and 9.3 shoulders/s.

**Speed formula** (per wrist, per frame; S is the smoothed shoulder width in pixels, x is the wrist’s horizontal pixel position, and the window is the oldest sample at least 100 ms old):

```latex
v = \frac{x_{t} - x_{t-\Delta t}}{\Delta t \cdot S} \quad \text{shoulders/s}, \qquad v_{m/s} \approx |v| \cdot 0.33\,\text{m}
```

The m/s estimate assumes a 0.33 m shoulder width (tunable). It is for the log only.

**Pseudocode**

```python
# every frame, after mirroring and running both models
S = ema(S, dist_px(pose[11], pose[12]), alpha=0.2)       # shoulder width, px
if vis(pose[11]) < 0.5 or vis(pose[12]) < 0.5:
    show_banner("STEP BACK - SHOW YOUR SHOULDERS"); skip detection

for arm in (RIGHT, LEFT):                                  # user's real sides
    w = pose[WRIST_INDEX[arm]]                             # see handedness note
    if vis(w) < 0.5: arm.history.clear(); continue
    arm.history.append((t, w.x_px, w.y_px)); drop samples older than 250 ms
    old = oldest sample with age >= 100 ms
    dx, dy, dt = w.x - old.x, w.y - old.y, t - old.t
    v = dx / dt / S                                        # signed, shoulders/s
    arm.speed = abs(v)

    if arm.state == IDLE and now >= arm.cooldown_until:
        if abs(v) >= THRESHOLD and abs(dx) >= 0.6 * S and abs(dy) <= 0.8 * abs(dx):
            arm.state, arm.peak = SWIPING, abs(v)
            arm.dir = "right" if dx > 0 else "left"
            fire_feedback(arm)        # sound + pop + HALF += 1, right now
            merge_check(arm)          # may upgrade to a full DAB
    elif arm.state == SWIPING:
        arm.peak = max(arm.peak, abs(v))
        if abs(v) < 0.6 * THRESHOLD or swipe_age > 200 ms:
            arm.state = IDLE
            arm.cooldown_until = now + 0.35 s
            finalize(arm)             # BEST = max(BEST, peak); queue log line

meter_value = ema(meter_value, max(RIGHT.speed, LEFT.speed), alpha=0.5)
```

**Rules the pseudocode relies on**

- **Fire first, measure after.** Sound, pop and the HALF counter happen on the trigger frame so the response feels instant. The peak speed, BEST and the log line are settled when the swipe ends, at most 200 ms later.
- **Full DAB merge.** When an arm fires, check whether the other arm fired in the same direction in the last 0.3 s. If so, turn the earlier half dab into a DAB: HALF goes down by one, DABS up by one, add two extra pops and replay the sound at full volume. Hold each log line until its 0.3 s merge window closes, so the terminal shows one `DAB!` line instead of two `HALF DAB!` lines.
- **Direction.** Because the frame is mirrored, screen-right is the user’s right, so a positive dx is a “right swipe”.
- **Hand boxes are separate.** Boxes come from the Hand Landmarker (bounding box of its 21 points, padded 15%, at least 80 px). Speed comes from the pose wrists, which stay locked on through motion blur when the hand model loses the hand.

**Handedness note (test this on first run).** MediaPipe’s hand model assumes a mirrored image, so after the flip its Left/Right labels match the user’s real hands. The pose model labels sides as they look in the image, so after the flip pose landmark 15 (“left wrist”) is the user’s real right wrist and 16 is the real left. Set `WRIST_INDEX = {RIGHT: 15, LEFT: 16}` and expose a `SWAP_SIDES` flag in config in case a camera driver already mirrors the feed.

## Visual spec

The look is a clean sci-fi HUD over the raw camera feed, broken up by loud cartoon pops. Sizes below assume a 1280x720 frame; scale them by frame width / 1280 for other sizes.

**HUD chips.** Every chip is a dark rectangle (black at 60% opacity) with a 4 px accent bar down its left edge and 10 px padding. Text is uppercase, light grey (#E8E8E8), drawn with OpenCV’s `FONT_HERSHEY_SIMPLEX` at scale 0.5, thickness 1, `LINE_AA`.

| Element | Position | Text | Accent |
| --- | --- | --- | --- |
| Title chip | Top-left, 16 px in | `DAB TRACKING` | Teal |
| Score chip | Under the title, 8 px gap | `DABS 00 / HALF 03 / BEST 7.8 SHOULDERS/S` (counts zero-padded to 2 digits, BEST to 1 decimal) | Amber |
| FPS chip | Top-right, 16 px in | Smoothed FPS, e.g. `21.2` | Teal |
| Meter label | Bottom-left, above the bar | `WRIST SPEED` | Teal |
| Speed bar | Bottom-left, 16 px in | 240x14 px dark track; fill = speed / 10, capped at full; white 2 px tick at the threshold (halfway by default) | Green fill below threshold, amber at or above |
| Status chip | Right of the speed bar, 24 px gap | `READY / Q TO EXIT`, or `COOLDOWN / Q TO EXIT` while either arm is cooling down | Teal, or amber during cooldown |
| Step-back banner | Centred | `STEP BACK - SHOW YOUR SHOULDERS`, `FONT_HERSHEY_DUPLEX` scale 1.0, white with a 2 px black drop shadow | None |

**Hand boxes.** A thin 1 px rectangle at 40% opacity, plus solid 3 px L-shaped corner brackets 18 px long. A small dark tag sits just above the top-left corner with the word `Left` or `Right` in white, mixed case. Left is teal, Right is lavender.

**HUSS pops.** These carry the personality, so they must not look like OpenCV text.

- **Word:** `HUSS` (config `POP_WORD`).
- **Font:** a rounded, heavy display font. Use Fredoka Bold from Google Fonts (SIL Open Font License), saved in `assets/fonts/`. Rendered with Pillow, since OpenCV can’t draw TTF fonts. Size 84 px at 1280 wide.
- **Fill:** a random colour from the pop palette, never the same colour twice in a row.
- **Outline:** a 5 px stroke in a dark shade of the fill (fill colour x 0.25), using Pillow’s `stroke_width` and `stroke_fill`.
- **Tilt:** random rotation between -25 and +25 degrees.
- **Placement:** start at the wrist, push 60 to 140 px further in the swipe direction, add up to 40 px of random jitter, then clamp so the whole word stays on screen.
- **Animation (0.9 s life):** scale 0.6 to 1.15 over the first 0.12 s (ease-out), settle to 1.0 by 0.2 s, drift 40 px upward over its life, full opacity until 0.55 s, then fade to 0 by 0.9 s.
- **Limits:** at most 12 pops alive; spawning a 13th removes the oldest.
- **Speed:** render one RGBA sprite per palette colour at startup and cache it. Per frame, only scale, rotate (`cv2.warpAffine` on the RGBA sprite) and alpha-blend into the frame region with uint8 maths.

**Colour palette** (hex shown; OpenCV takes BGR, so reverse the channel order in code)

| Name | Hex | Used for |
| --- | --- | --- |
| Teal | #34E3A4 | Left hand box, teal accents, speed bar below threshold |
| Lavender | #B79CFF | Right hand box |
| Amber | #F5BE3D | Score chip accent, speed bar at threshold, cooldown status |
| Pop lavender | #C59BFF | Pop fill |
| Pop sky | #4FC6F7 | Pop fill |
| Pop coral | #FF6B7A | Pop fill |
| Pop mint | #5CF2A8 | Pop fill |
| Pop gold | #FFC23D | Pop fill |

## Audio spec

The sound must start within 50 ms of the trigger and never repeat the same clip twice in a row. The original loaded six clips cut from one file, `HUSSHUSS.mp3`.

**Loading**

1. Look in `assets/sounds/`. If it holds several audio files (.wav, .ogg, .mp3), each file is one clip.
2. If it holds exactly one file, split it on silence into clips:
   - Load it with `pygame.mixer.Sound`, then get samples with `pygame.sndarray.array()`.
   - Measure loudness in 20 ms frames. Treat frames below 10% of the file’s peak loudness as silence.
   - Cut wherever silence lasts at least 120 ms. Keep clips between 80 ms and 1.5 s long, with 10 ms of padding and a 5 ms fade at each end.
   - Turn each piece back into a sound with `pygame.sndarray.make_sound()`. This needs no ffmpeg.
3. Print `Loaded N sounds from <filename>.`
4. If the folder is empty or loading fails, synthesise a 180 ms filtered-noise “whoosh” as the only clip, print a one-line hint about adding a sound, and carry on.

**Playback**

- Initialise the mixer before the camera at 44.1 kHz, 16-bit, stereo, with a 512-sample buffer for low latency. Allow 8 channels.
- Half dab: a random clip (not the previous one) at volume 0.8.
- Full DAB: a random clip at volume 1.0.
- Playback never blocks the video loop.
- M toggles mute; the status chip shows `MUTED` after the state text while muted.

**Rights.** Ship no third-party audio in the repo. The user drops in a clip they recorded or have the rights to use.

## Tech stack and architecture

A single-process Python app: OpenCV for camera, window and HUD, MediaPipe for tracking, Pillow for pop text, pygame-ce for sound. The original was built this way, judging by the file names and log lines on screen.

| Piece | Choice | Notes |
| --- | --- | --- |
| Language | Python 3.11 or 3.12 | MediaPipe supports 3.9 to 3.14; 3.11 and 3.12 have the safest wheel coverage across every dependency |
| Tracking | `mediapipe` Tasks API: `vision.HandLandmarker` and `vision.PoseLandmarker` | Use the Tasks API, not the legacy `mp.solutions` API |
| Camera, window, HUD | `opencv-python` | `cv2.VideoCapture`, `cv2.imshow`, `cv2.putText` |
| Pop text | `Pillow` | TTF fonts with outline stroke |
| Audio | `pygame-ce` | Low-latency mixer, overlapping channels, numpy sample access |
| Maths | `numpy` |  |
| Hand model | `hand_landmarker.task` | [Download](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full/resolve/main/hand_landmarker.task) |
| Pose model | `pose_landmarker_lite.task` (the fastest of the three pose bundles) | [Download](https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Lite/resolve/main/pose_landmarker_lite.task) |

Model URLs and Python versions are from Google’s [hand](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker), [pose](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker) and [Python setup](https://developers.google.cn/edge/mediapipe/solutions/setup_python) pages. Platform limit: MediaPipe’s prebuilt wheels cover Apple Silicon Macs, Windows (x86\_64, arm64) and Linux (x86\_64, arm64), not Intel Macs.

**File structure**

```text
dab-tracker/
  dab_tracker.py      # entry point: main loop, key handling, counters, log queue
  config.py           # every tunable value (see Configuration)
  tracking.py         # camera setup, model download + loading, landmark extraction
  detector.py         # wrist history, speed, swipe state machine, DAB merge (pure logic, no OpenCV)
  effects.py          # Pop dataclass, sprite cache, pop spawning + animation
  hud.py              # draw_chip, draw_meter, draw_hand_box, draw_banner
  audio.py            # sound bank loading, silence splitting, playback, mute
  assets/fonts/       # Fredoka-Bold.ttf
  assets/sounds/      # the user's clip(s); empty in the repo
  models/             # downloaded .task files (git-ignored)
  tests/test_detector.py
  requirements.txt
  README.md           # setup, run, tune, troubleshoot
```

**Per-frame loop**

1. Read a frame. If reading fails 3 times in a row, print the camera fix-it message and exit.
2. Flip it horizontally.
3. Make a 640-px-wide RGB copy for inference and wrap it as an `mp.Image`. Timestamp = `time.monotonic_ns() // 1_000_000`.
4. Run `detect_for_video` on both landmarkers (synchronous VIDEO mode keeps results in step with the frame).
5. Pass the pose and hand results to `detector.update(t, ...)`, which returns trigger and finalize events.
6. For each trigger: play a sound, spawn pops, bump counters. For each finalize: update BEST and queue the log line.
7. Draw on the full-size frame in this order: hand boxes, pops, HUD (HUD stays on top so it is always readable).
8. `cv2.imshow`, then `cv2.waitKey(1)` for key handling.
9. Print any queued log lines whose 0.3 s merge window has closed.

**Design rules for the agent**

- `detector.py` takes plain numbers (timestamp, wrist and shoulder positions, visibilities) and returns events. It imports nothing from OpenCV or MediaPipe, so it can be unit-tested with synthetic wrist tracks.
- These log lines are harmless and should not be “fixed”: `Created TensorFlow Lite XNNPACK delegate for CPU`, `Using NORM_RECT without IMAGE_DIMENSIONS is only supported for the square ROI`, and the macOS AVFoundation Continuity Camera warning. Quieten them with `GLOG_minloglevel=2` set before importing mediapipe, if possible.

## Configuration

Every value below lives in `config.py` as a plain constant; nothing that affects feel is hard-coded elsewhere. Tune `SPEED_THRESHOLD` first, then `COOLDOWN_S` and `MIN_TRAVEL`.

| Name | Default | Unit | What it controls |
| --- | --- | --- | --- |
| `WINDOW_TITLE` | “Dab Tracking” | text | Window title |
| `CAMERA_INDEX` | 0 | index | Which webcam to open |
| `FRAME_WIDTH`, `FRAME_HEIGHT` | 1280, 720 | px | Requested capture size |
| `INFERENCE_WIDTH` | 640 | px | Width of the copy sent to MediaPipe |
| `MIRROR` | True | flag | Flip the frame like a mirror |
| `SWAP_SIDES` | False | flag | Swap Left/Right if a camera driver already mirrors |
| `MIN_VISIBILITY` | 0.5 | 0 to 1 | Pose landmark confidence needed to use a point |
| `SHOULDER_EMA_ALPHA` | 0.2 | 0 to 1 | Smoothing of shoulder width |
| `SPEED_WINDOW_MS` | 100 | ms | Look-back window for wrist speed |
| `HISTORY_MS` | 250 | ms | How much wrist history to keep |
| `SPEED_THRESHOLD` | 5.0 | shoulders/s | Speed that triggers a swipe |
| `MIN_TRAVEL` | 0.6 | shoulder-widths | Sideways distance needed within the window |
| `MAX_VERTICAL_RATIO` | 0.8 | ratio | Max vertical movement as a share of horizontal |
| `SWIPE_END_RATIO` | 0.6 | x threshold | Speed below which a swipe is over |
| `SWIPE_MAX_MS` | 200 | ms | Longest a single swipe can last |
| `COOLDOWN_S` | 0.35 | s | Per-arm wait before the next swipe can fire |
| `DAB_MERGE_S` | 0.3 | s | Window for two arms to merge into a full DAB |
| `METER_MAX` | 10.0 | shoulders/s | Speed shown as a full meter |
| `METER_EMA_ALPHA` | 0.5 | 0 to 1 | Meter smoothing |
| `SHOULDER_WIDTH_M` | 0.33 | m | Assumed shoulder width for the m/s estimate |
| `POP_WORD` | “HUSS” | text | Word shown in pops |
| `POP_FONT` | assets/fonts/Fredoka-Bold.ttf | path | Pop font |
| `POP_FONT_SIZE` | 84 | px at 1280 wide | Pop text size |
| `POP_COLORS` | the five pop colours in the palette | hex list | Pop fill colours |
| `POP_LIFE_S` | 0.9 | s | How long a pop lasts |
| `POP_TILT_DEG` | 25 | degrees | Max random tilt either way |
| `POP_MAX` | 12 | count | Max pops on screen |
| `POPS_PER_DAB` | 3 | count | Pops for a full DAB |
| `SOUND_DIR` | assets/sounds | path | Where clips are loaded from |
| `HALF_VOLUME`, `DAB_VOLUME` | 0.8, 1.0 | 0 to 1 | Playback volume |
| `AUDIO_CHANNELS` | 8 | count | Max overlapping sounds |
| `SILENCE_RATIO` | 0.10 | x peak | Loudness counted as silence when splitting |
| `MIN_SILENCE_MS` | 120 | ms | Silence length that splits two clips |
