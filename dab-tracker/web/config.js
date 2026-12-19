// Every tunable for the browser version, mirrored from ../config.py with the same defaults.
// Sizes are at the 720p design and scaled by min(canvas width, height) / 720.

export const config = {
  WINDOW_TITLE: "Dab Tracking",
  MIRROR: true,
  SWAP_HAND_LABELS: true, // Left/Right tags came out reversed on the test webcam
  SWAP_WRISTS: false, // set true if pops appear near the wrong hand
  INFERENCE_WIDTH: 480, // desktop
  INFERENCE_WIDTH_MOBILE: 320, // phones and tablets
  DESIGN_SIZE: 720, // HUD and pops are designed for a 720 px short side

  // Models (MediaPipe Tasks for Web)
  TASKS_VISION_VERSION: "1.5.0",
  HAND_MODEL_URL:
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
  POSE_MODEL_URL:
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
  MAX_HANDS: 2,
  NUM_POSES: 1,
  SHOULDER_INDICES: [11, 12],
  WRIST_INDEX: { right: 15, left: 16 },

  // Tracking and detection
  MIN_VISIBILITY: 0.5,
  SHOULDER_EMA_ALPHA: 0.2,
  SPEED_WINDOW_MS: 100,
  HISTORY_MS: 250,
  SPEED_THRESHOLD: 5.0,
  THRESHOLD_STEP: 0.5,
  MIN_TRAVEL: 0.6,
  MAX_VERTICAL_RATIO: 0.8,
  SWIPE_END_RATIO: 0.6,
  SWIPE_MAX_MS: 200,
  COOLDOWN_S: 0.35,
  DAB_MERGE_S: 0.3,
  REQUIRE_CROSS: true,
  CROSS_SPEED_THRESHOLD: 2.5,
  CROSS_SPEED_WINDOW_S: 0.3,
  CROSS_LINE: 0.15,
  CROSS_RELEASE: 0.35,
  CROSS_MAX_DROP: 0.8,
  CROSS_MIN_VISIBILITY: 0.2,
  TURN_WIDTH_RATIO: 0.65,
  TURN_REF_S: 2.0,
  DAB_MERGE_SAME_DIRECTION: false,
  METER_MAX: 10.0,
  METER_EMA_ALPHA: 0.5,
  SHOULDER_WIDTH_M: 0.33,
  FPS_EMA_ALPHA: 0.1,

  // Hand boxes
  HAND_BOX_PAD: 0.15,
  HAND_BOX_MIN_PX: 80,

  // Colours
  TEAL: "#34E3A4",
  LAVENDER: "#B79CFF",
  AMBER: "#F5BE3D",
  METER_GREEN: "#00C850",
  CHIP_TEXT: "#E8E8E8",
  LEFT_HAND_COLOR: "#34E3A4",
  RIGHT_HAND_COLOR: "#B79CFF",

  // HUD (px at the 720p design)
  CHIP_ALPHA: 0.6,
  CHIP_ACCENT_PX: 4,
  CHIP_PAD_PX: 10,
  CHIP_MARGIN_PX: 16,
  CHIP_GAP_PX: 8,
  CHIP_FONT_PX: 15, // OpenCV Hershey scale 0.5 renders about 15 px tall caps+descent
  METER_W: 240,
  METER_H: 14,
  METER_TICK_PX: 2,
  STATUS_GAP_PX: 24,
  BANNER_TEXT: "STEP BACK - SHOW YOUR SHOULDERS",
  BANNER_FONT_PX: 30,
  BANNER_SHADOW_PX: 2,
  BOX_LINE_ALPHA: 0.4,
  BOX_BRACKET_PX: 18,
  BOX_BRACKET_THICKNESS: 3,
  TAG_FONT_PX: 13,
  TAG_ALPHA: 0.7,

  // Pops
  POP_WORD: "HUSS",
  POP_FONT_FAMILY: "Fredoka",
  POP_FONT_URL: "fonts/Fredoka-Bold.ttf",
  POP_FONT_WEIGHT: 700,
  POP_FONT_SIZE: 84,
  POP_STROKE_PX: 5,
  POP_STROKE_SHADE: 0.25,
  POP_COLORS: ["#C59BFF", "#4FC6F7", "#FF6B7A", "#5CF2A8", "#FFC23D"],
  POP_LIFE_S: 0.9,
  POP_TILT_DEG: 25,
  POP_MAX: 12,
  POPS_PER_DAB: 3,
  POP_START_SCALE: 0.6,
  POP_PEAK_SCALE: 1.15,
  POP_GROW_S: 0.12,
  POP_SETTLE_S: 0.2,
  POP_FADE_START_S: 0.55,
  POP_DRIFT_PX: 40,
  POP_PUSH_MIN_PX: 60,
  POP_PUSH_MAX_PX: 140,
  POP_JITTER_PX: 40,

  // Audio
  SOUND_FILE: "sounds/huss.mp3", // loaded when present; split on silence into clips
  HALF_VOLUME: 0.8,
  DAB_VOLUME: 1.0,
  AUDIO_CHANNELS: 8,
  SILENCE_RATIO: 0.1,
  MIN_SILENCE_MS: 120,
  LOUDNESS_FRAME_MS: 20,
  CLIP_MIN_MS: 80,
  CLIP_MAX_MS: 1500,
  CLIP_PAD_MS: 10,
  CLIP_FADE_MS: 5,
  WHOOSH_MS: 180,
};
