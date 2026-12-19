# Dab Tracker: acceptance checklist

Dec 18, 2026 · companion to `Dab Tracker PRD.md` (the "Acceptance checklist" section it refers to)

How each item is verified:

- **[auto]** automated: unit test in `tests/test_detector.py` (`pytest`)
- **[no-cam]** verifiable without a webcam: code reading, a script, or running with the camera unplugged
- **[person]** needs a person at the webcam

## Functional requirements

### Tracking

- [ ] **T1** Opens camera `CAMERA_INDEX` at 1280x720 and mirrors every frame before inference and display. **[person]** (mirroring), **[no-cam]** (index/size read from config)
- [ ] **T2** Hand Landmarker (max 2) and Pose Landmarker (1) run every frame in VIDEO mode with strictly increasing ms timestamps, via the Tasks API. **[no-cam]** (code review), **[person]** (no timestamp errors during a 2-minute run)
- [ ] **T3** Your real right hand is tagged "Right" (lavender), real left "Left" (teal). **[person]**
- [ ] **T4** Shoulder width uses landmarks 11/12 with EMA; either shoulder below 0.5 visibility shows STEP BACK and pauses detection. **[auto]** (pause logic), **[person]** (banner)

### Detection

- [ ] **D1** Wrist speed (landmarks 15/16) in shoulder-widths/s over a ~100 ms window. **[auto]**
- [ ] **D2** Fires only at speed >= threshold, travel >= 0.6 shoulder-widths, mostly horizontal; 0.35 s per-arm cooldown. **[auto]**, **[person]** (feel)
- [ ] **D3** Logged speed is the swipe's peak, not the trigger frame; BEST updates on a new high. **[auto]**
- [ ] **D4** Both arms, same direction, within 0.3 s merge into one DAB (HALF -1, DABS +1, one `DAB!` log line); opposite directions don't merge. **[auto]**, **[person]**

### Feedback

- [ ] **F1** Every half dab plays a random clip, never the same twice in a row, up to 8 overlapping. **[person]** (hearing), **[no-cam]** (clip choice / channel count by reading or a small script)
- [ ] **F2** One pop per half dab near the swiping wrist, three per DAB, styled per the visual spec (Fredoka, outline, tilt, palette, 0.9 s animation, max 12). **[person]**
- [ ] **F3** HUD chips, meter (green below / amber at threshold, tick at threshold) and hand boxes match the visual spec. **[person]**
- [ ] **F4** Log line format exactly `HALF DAB! right swipe / 5.2 shoulders/s / ~1.6 m/s` (or `DAB! ...`). **[auto]** if the formatter is unit-tested, otherwise **[person]**

### Controls

- [ ] **C1** Q or Esc quits cleanly and releases camera and audio (camera light turns off, no traceback). **[person]**
- [ ] **C2** R resets, M mutes (MUTED shown), +/- change threshold by 0.5 and print it, D toggles debug overlay. **[person]**
- [ ] **C3** One-line session summary printed on exit. **[person]**

### Reliability

- [ ] **R1** Camera that won't open prints the OS-specific fix and exits with code 1. **[no-cam]** (unplug/disable the camera or set `CAMERA_INDEX = 9`, check `echo $?` / `$LASTEXITCODE`)
- [ ] **R2** Missing models download to `models/`; on failure the exact URLs and target folder are printed. **[no-cam]** (delete `models/`, run once online and once offline)
- [ ] **R3** App keeps running when a hand or the whole body leaves view; meter uses the visible wrist and falls to 0 when none. **[auto]** (logic), **[person]** (walk out of frame)

## Goals

- [ ] **G1** Response under ~100 ms from swipe to sound + pop (feedback fires on the trigger frame). **[auto]** (event emitted on trigger frame), **[person]** (feels instant; optional slow-mo phone video)
- [ ] **G2** Slow or ordinary movement (waving, reaching, scratching your head) never fires. **[auto]** (slow-track tests), **[person]**
- [ ] **G3** Above 20 FPS on a 2020+ laptop with pops on screen. **[person]** (watch the FPS chip for 30 s while swiping)
- [ ] **G4** Every feel-affecting value is in `config.py` only. **[no-cam]** (review / grep the other modules for literal thresholds, colours, word, paths)
- [ ] **G5** Runs on macOS (Apple Silicon), Windows and Linux. **[no-cam]** (clean `pip install -r requirements.txt` on each), **[person]** (one live run per OS; Intel Macs unsupported by MediaPipe)
- [ ] **G6** No network after first-run model download; no third-party audio in the repo. **[no-cam]**

## Manual test script (in front of the camera, ~10 minutes)

Stand 1.5-2 m back, upper body and both arms in view, good front lighting.

1. **Startup.** Run `python dab_tracker.py`. Expect `Loaded N sounds from <file>.` and the step-back hint, then the "Dab Tracking" window with `DABS 00 / HALF 00 / BEST 0.0 SHOULDERS/S`.
2. **Mirror + handedness.** Raise only your real right hand. It should appear on the right of the screen, in a lavender box tagged **Right**. Swap to the left hand: teal, **Left**. Then swipe your right arm toward screen-right: the log must say `right swipe`. If the tags or direction are reversed, set `SWAP_SIDES = True` in `config.py` and repeat.
3. **Step back banner.** Step close until your shoulders leave the frame: `STEP BACK - SHOW YOUR SHOULDERS` appears and swipes don't fire. Step back: banner clears.
4. **No false triggers.** For 30 s, wave, reach for something, touch your face, walk side to side. Nothing should fire. The meter should move but stay green.
5. **Threshold tuning.** Do 10 deliberate fast swipes with one arm, then 10 with the other. Note the logged speeds (the recording saw 5.2-9.3).
   - Fewer than ~9/10 fire: press `-` (0.5 at a time) until they do.
   - Step 4 movements fired: press `+`.
   - Write the final value into `SPEED_THRESHOLD` in `config.py`. If double-fires happen on one swipe, raise `COOLDOWN_S`; if short flicks fire, raise `MIN_TRAVEL`.
6. **Half dab feedback.** On each swipe check: sound with no noticeable lag, one HUSS pop near the hand pushed in the swipe direction, HALF +1, BEST updates only on a faster swipe, status shows COOLDOWN briefly, one `HALF DAB! ...` log line.
7. **Full DAB.** Swipe both arms the same way at the same time. Expect DABS +1 (HALF unchanged), three pops, a louder sound and one `DAB! ...` line. Then swipe the arms in opposite directions: two half dabs, no DAB.
8. **Pop limit + FPS.** Swipe rapidly for 10 s. No more than 12 pops on screen; FPS chip stays above 20.
9. **Dropout.** Hide one hand behind your back: the meter follows the other wrist. Walk out of frame: the app keeps running and the meter falls to 0. Walk back: tracking resumes.
10. **Keys.** `M`: sound off, status shows MUTED; `M` again to unmute. `D`: debug landmarks and trails appear and disappear. `R`: counters reset to 00 / 00 / 0.0. `+` / `-`: new threshold printed each time.
11. **Quit.** Press `Q`: window closes, camera light goes off, the session summary line prints. Start again and quit with `Esc`.
12. **Camera denied.** Close the app, then deny camera access (macOS: System Settings > Privacy & Security > Camera, untick your terminal/IDE; Windows: Settings > Privacy & security > Camera, turn off desktop app access) or set `CAMERA_INDEX = 9`. Run again: a clear fix-it message prints and the process exits with code 1, no traceback. Restore access afterwards.
