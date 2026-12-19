"""Every tunable value for Dab Tracker.

Tune SPEED_THRESHOLD first, then COOLDOWN_S and MIN_TRAVEL.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Window and camera
WINDOW_TITLE = "Dab Tracking"
CAMERA_INDEX = 0
FRAME_WIDTH, FRAME_HEIGHT = 1280, 720
INFERENCE_WIDTH = 640
MIRROR = True
SWAP_HAND_LABELS = True  # Left/Right tags came out reversed on the test webcam
SWAP_WRISTS = False  # set True if pops appear near the wrong hand
CAMERA_READ_FAILURES = 3  # consecutive failed reads before giving up
RECORD_FPS = 30  # frame rate written by --record (frames repeat to keep real time)

# Models (downloaded to MODEL_DIR on first run)
MODEL_DIR = ROOT / "models"
HAND_MODEL_URL = (
    "https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full"
    "/resolve/main/hand_landmarker.task"
)
POSE_MODEL_URL = (
    "https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Lite"
    "/resolve/main/pose_landmarker_lite.task"
)
MAX_HANDS = 2
NUM_POSES = 1

# Pose landmark indices. After the mirror flip, pose "left wrist" (15) is the user's real right.
SHOULDER_INDICES = (11, 12)
WRIST_INDEX = {"right": 15, "left": 16}

# Tracking and detection
MIN_VISIBILITY = 0.5
SHOULDER_EMA_ALPHA = 0.2
SPEED_WINDOW_MS = 100
HISTORY_MS = 250
SPEED_THRESHOLD = 5.0  # shoulders/s
THRESHOLD_STEP = 0.5  # +/- keys
MIN_TRAVEL = 0.6  # shoulder-widths within the speed window
MAX_VERTICAL_RATIO = 0.8
SWIPE_END_RATIO = 0.6
SWIPE_MAX_MS = 200
COOLDOWN_S = 0.35
DAB_MERGE_S = 0.3
# Crossing mode (Huss Huss): a count fires when one wrist sweeps fast from its own side across to
# the centre line of your body, at chest-to-face height. Each arm counts on its own; both arms
# within DAB_MERGE_S make a full DAB. Swinging out, slow moves and low swings don't count.
REQUIRE_CROSS = True
CROSS_SPEED_THRESHOLD = 2.5  # shoulders/s toward the other side (+/- keys adjust it live)
CROSS_SPEED_WINDOW_S = 0.3  # how recent that fast inward motion must be
CROSS_LINE = 0.15  # shoulder-widths from the centre line (toward the wrist's own side) to count
CROSS_RELEASE = 0.35  # the wrist must get back out this far before that arm can count again
CROSS_MAX_DROP = 0.8  # shoulder-widths the wrist may be below the shoulders (chest level)
CROSS_MIN_VISIBILITY = 0.2  # crossed wrists hide each other, so accept lower pose confidence
# Turns (the dance turns its back to the camera): skip detection while the shoulders look
# narrower than this share of their widest width over the last TURN_REF_S seconds.
TURN_WIDTH_RATIO = 0.65
TURN_REF_S = 2.0
# Full DAB merge: with crossing on, both arms crossing together (an X) is one DAB even though
# they move in opposite directions. Set True to only merge same-direction swipes (PRD default).
DAB_MERGE_SAME_DIRECTION = False
METER_MAX = 10.0
METER_EMA_ALPHA = 0.5
SHOULDER_WIDTH_M = 0.33
FPS_EMA_ALPHA = 0.1

# Hand boxes
HAND_BOX_PAD = 0.15
HAND_BOX_MIN_PX = 80

# Colours (hex RGB; hud.py converts to BGR for OpenCV)
TEAL = "#34E3A4"
LAVENDER = "#B79CFF"
AMBER = "#F5BE3D"
METER_GREEN = "#00C850"  # speed bar below threshold (spec: "green")
CHIP_TEXT = "#E8E8E8"
LEFT_HAND_COLOR = TEAL
RIGHT_HAND_COLOR = LAVENDER

# HUD (sizes at 1280 wide; scaled by frame width / 1280)
CHIP_ALPHA = 0.6
CHIP_ACCENT_PX = 4
CHIP_PAD_PX = 10
CHIP_MARGIN_PX = 16
CHIP_GAP_PX = 8
CHIP_FONT_SCALE = 0.5
METER_W, METER_H = 240, 14
METER_TICK_PX = 2
STATUS_GAP_PX = 24
BANNER_TEXT = "STEP BACK - SHOW YOUR SHOULDERS"
BANNER_FONT_SCALE = 1.0
BANNER_SHADOW_PX = 2
BOX_LINE_ALPHA = 0.4
BOX_BRACKET_PX = 18
BOX_BRACKET_THICKNESS = 3
TAG_FONT_SCALE = 0.45
TAG_ALPHA = 0.7

# Pops
POP_WORD = "HUSS"
POP_FONT = ROOT / "assets" / "fonts" / "Fredoka-Bold.ttf"
POP_FONT_URL = "https://github.com/google/fonts/raw/main/ofl/fredoka/Fredoka%5Bwdth,wght%5D.ttf"
POP_FONT_LICENSE_URL = "https://github.com/google/fonts/raw/main/ofl/fredoka/OFL.txt"
POP_FONT_WEIGHT = 700  # Bold axis value of the variable Fredoka font
POP_FONT_SIZE = 84
POP_STROKE_PX = 5
POP_STROKE_SHADE = 0.25
POP_COLORS = ["#C59BFF", "#4FC6F7", "#FF6B7A", "#5CF2A8", "#FFC23D"]
POP_LIFE_S = 0.9
POP_TILT_DEG = 25
POP_MAX = 12
POPS_PER_DAB = 3
POP_START_SCALE = 0.6
POP_PEAK_SCALE = 1.15
POP_GROW_S = 0.12
POP_SETTLE_S = 0.2
POP_FADE_START_S = 0.55
POP_DRIFT_PX = 40
POP_PUSH_MIN_PX, POP_PUSH_MAX_PX = 60, 140
POP_JITTER_PX = 40

# Audio
SOUND_FILE = ROOT / "audio" / "huss.mp3"  # used when present; split on silence into clips
SOUND_DIR = ROOT / "assets" / "sounds"  # fallback when SOUND_FILE is missing
SOUND_EXTENSIONS = (".wav", ".ogg", ".mp3")
HALF_VOLUME, DAB_VOLUME = 0.8, 1.0
AUDIO_CHANNELS = 8
MIXER_RATE = 44100
MIXER_BUFFER = 512
SILENCE_RATIO = 0.10
MIN_SILENCE_MS = 120
LOUDNESS_FRAME_MS = 20
CLIP_MIN_MS, CLIP_MAX_MS = 80, 1500
CLIP_PAD_MS = 10
CLIP_FADE_MS = 5
WHOOSH_MS = 180
