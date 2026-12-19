// Dab Tracker in the browser: camera, MediaPipe tracking, detector, pops, sound and HUD.

import { config as C } from "./config.js";
import { Detector } from "./detector.js";
import { drawHud, drawHandBox, drawDebug } from "./hud.js";
import { PopManager } from "./effects.js";
import { AudioBank } from "./audio.js";

const CDN = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${C.TASKS_VISION_VERSION}`;
const $ = (id) => document.getElementById(id);
const video = $("video");
const canvas = $("canvas");
const ctx = canvas.getContext("2d");
const infer = document.createElement("canvas");
const ictx = infer.getContext("2d", { willReadFrequently: false });
const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent) || navigator.maxTouchPoints > 1;

const state = {
  running: false,
  facing: "user",
  stream: null,
  hands: null,
  pose: null,
  delegate: "",
  debug: false,
  fps: 0,
  lastFrame: 0,
  lastTs: 0,
  raf: 0,
  wakeLock: null,
  res: { hands: [], shoulders: null, wrists: { right: null, left: null }, pose: [] },
};
window.dabTracker = state; // handy in the console and for automated checks
const detector = new Detector();
const pops = new PopManager();
const audio = new AudioBank();

function message(text) {
  $("message").textContent = text;
}

let toastTimer;
function toast(text) {
  const el = $("toast");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 2500);
}

// ---- Startup -------------------------------------------------------------------------------

async function loadModels() {
  const { FilesetResolver, HandLandmarker, PoseLandmarker } = await import(`${CDN}/vision_bundle.mjs`);
  const fileset = await FilesetResolver.forVisionTasks(`${CDN}/wasm`);
  const make = async (delegate) => {
    const hands = await HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: C.HAND_MODEL_URL, delegate },
      runningMode: "VIDEO",
      numHands: C.MAX_HANDS,
    });
    const pose = await PoseLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: C.POSE_MODEL_URL, delegate },
      runningMode: "VIDEO",
      numPoses: C.NUM_POSES,
    });
    return { hands, pose };
  };
  try {
    Object.assign(state, await make("GPU"), { delegate: "GPU" });
  } catch (e) {
    console.warn("GPU delegate unavailable, using CPU:", e?.message ?? e);
    Object.assign(state, await make("CPU"), { delegate: "CPU" });
  }
}

async function openCamera(facing) {
  state.stream?.getTracks().forEach((t) => t.stop());
  const constraints = {
    audio: false,
    video: { facingMode: { ideal: facing }, width: { ideal: 1280 }, height: { ideal: 720 } },
  };
  state.stream = await navigator.mediaDevices.getUserMedia(constraints);
  video.srcObject = state.stream;
  await video.play();
  state.facing = facing;
}

function cameraError(e) {
  const name = e?.name ?? "";
  if (name === "NotAllowedError" || name === "SecurityError") {
    return "Camera access was blocked.\nAllow the camera for this site in your browser settings, then tap Start again.";
  }
  if (name === "NotFoundError" || name === "OverconstrainedError" || name === "DevicesNotFoundError") {
    return "No camera was found on this device.";
  }
  if (name === "NotReadableError") return "The camera is in use by another app. Close it and tap Start again.";
  return `Could not start the camera: ${e?.message ?? e}`;
}

async function start() {
  const btn = $("startBtn");
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    message("The camera needs a secure page.\nOpen this app over HTTPS (or http://localhost on a computer).");
    return;
  }
  btn.disabled = true;
  await audio.unlock().catch(() => {}); // inside the tap: unlocks sound on iOS
  message("Starting the camera…");
  try {
    await openCamera("user");
  } catch (e) {
    message(cameraError(e));
    btn.disabled = false;
    return;
  }
  if (!state.hands) {
    message("Loading the tracking models (first time takes a few seconds)…");
    try {
      await loadModels();
    } catch (e) {
      console.error(e);
      message("Could not load the tracking models. Check your internet connection and tap Start to retry.");
      btn.disabled = false;
      return;
    }
  }
  await document.fonts.load(`${C.POP_FONT_WEIGHT} 40px ${C.POP_FONT_FAMILY}`).catch(() => {});
  const soundMsg = await audio.loadDefault();
  console.log(soundMsg);
  toast(soundMsg);
  console.log("Sweep an arm fast across your chest. Keys: R reset, M mute, +/- threshold, D debug, C camera.");
  message("");
  $("start").hidden = true;
  $("toolbar").hidden = false;
  btn.disabled = false;
  state.running = true;
  requestWakeLock();
  updateThreshold();
  loop();
}

async function requestWakeLock() {
  try {
    state.wakeLock = await navigator.wakeLock?.request("screen");
  } catch {
    /* not supported or denied: the screen may dim */
  }
}

// ---- Geometry ------------------------------------------------------------------------------

function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = Math.round(canvas.clientWidth * dpr);
  const h = Math.round(canvas.clientHeight * dpr);
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  return dpr;
}

function insets(dpr) {
  const cs = getComputedStyle($("safe"));
  const px = (v) => parseFloat(v) * dpr || 0;
  const bar = $("toolbar").hidden ? 0 : $("toolbar").offsetHeight * dpr;
  return {
    top: px(cs.paddingTop),
    right: px(cs.paddingRight),
    bottom: Math.max(px(cs.paddingBottom), bar),
    left: px(cs.paddingLeft),
  };
}

/** Cover-fit the video into the canvas; returns a mapper from normalized coords to canvas px. */
function coverMap() {
  const vw = video.videoWidth;
  const vh = video.videoHeight;
  const W = canvas.width;
  const H = canvas.height;
  const k = Math.max(W / vw, H / vh);
  const dw = vw * k;
  const dh = vh * k;
  const ox = (W - dw) / 2;
  const oy = (H - dh) / 2;
  return { ox, oy, dw, dh, map: (x, y) => [ox + x * dw, oy + y * dh] };
}

// ---- Main loop -----------------------------------------------------------------------------

function track(mirror, cover) {
  const vw = video.videoWidth;
  const vh = video.videoHeight;
  const iw = isMobile ? C.INFERENCE_WIDTH_MOBILE : C.INFERENCE_WIDTH;
  const ih = Math.round((vh * iw) / vw);
  if (infer.width !== iw || infer.height !== ih) {
    infer.width = iw;
    infer.height = ih;
  }
  ictx.save();
  if (mirror) {
    ictx.translate(iw, 0);
    ictx.scale(-1, 1);
  }
  ictx.drawImage(video, 0, 0, iw, ih);
  ictx.restore();
  const ts = Math.max(performance.now(), state.lastTs + 1); // strictly increasing
  state.lastTs = ts;
  const hr = state.hands.detectForVideo(infer, ts);
  const pr = state.pose.detectForVideo(infer, ts);

  const hands = [];
  (hr.landmarks ?? []).forEach((lms, i) => {
    let label = hr.handedness?.[i]?.[0]?.categoryName ?? hr.handednesses?.[i]?.[0]?.categoryName ?? "Right";
    if (C.SWAP_HAND_LABELS) label = label === "Left" ? "Right" : "Left";
    const pts = lms.map((p) => cover.map(p.x, p.y));
    hands.push([label, handBox(pts)]);
  });
  let shoulders = null;
  let pose = [];
  const wrists = { right: null, left: null };
  if (pr.landmarks?.length) {
    pose = pr.landmarks[0].map((p) => [...cover.map(p.x, p.y), p.visibility ?? 0]);
    let [a, b] = C.SHOULDER_INDICES;
    let idx = { ...C.WRIST_INDEX };
    if (C.SWAP_WRISTS) {
      idx = { right: idx.left, left: idx.right };
      [a, b] = [b, a];
    }
    shoulders = [pose[a], pose[b]];
    wrists.right = pose[idx.right];
    wrists.left = pose[idx.left];
  }
  return { hands, shoulders, wrists, pose };
}

function handBox(pts) {
  const s = Math.min(canvas.width, canvas.height) / C.DESIGN_SIZE;
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const w = Math.max((x1 - x0) * (1 + 2 * C.HAND_BOX_PAD), C.HAND_BOX_MIN_PX * s);
  const h = Math.max((y1 - y0) * (1 + 2 * C.HAND_BOX_PAD), C.HAND_BOX_MIN_PX * s);
  const cx = (x0 + x1) / 2;
  const cy = (y0 + y1) / 2;
  return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2];
}

function loop() {
  if (!state.running) return;
  state.raf = requestAnimationFrame(loop);
  if (video.readyState < 2 || !video.videoWidth) return;
  const dpr = resize();
  const W = canvas.width;
  const H = canvas.height;
  const s = Math.min(W, H) / C.DESIGN_SIZE;
  pops.setScale(s);
  const mirror = C.MIRROR && state.facing === "user";
  const cover = coverMap();

  ctx.save();
  if (mirror) {
    ctx.translate(W, 0);
    ctx.scale(-1, 1);
  }
  ctx.drawImage(video, cover.ox, cover.oy, cover.dw, cover.dh);
  ctx.restore();

  const now = performance.now() / 1000;
  try {
    state.res = track(mirror, cover);
  } catch (e) {
    console.error("Tracking failed:", e);
  }
  const res = state.res;
  const result = detector.update(now, res.shoulders, res.wrists);
  for (const trig of result.triggers) {
    audio.play(trig.merged);
    const n = trig.merged ? C.POPS_PER_DAB - 1 : 1;
    for (let i = 0; i < n; i++) pops.spawn(trig.x, trig.y, trig.direction, now, W, H);
  }
  for (const [label, box] of res.hands) drawHandBox(ctx, box, label, s);
  pops.draw(ctx, now);
  const inset = insets(dpr);
  if (state.debug) {
    const trails = [
      [C.LEFT_HAND_COLOR, detector.wristTrail("left")],
      [C.RIGHT_HAND_COLOR, detector.wristTrail("right")],
    ];
    drawDebug(ctx, res.pose, trails, detector, s, inset, result.paused, result.turned);
  }
  if (state.lastFrame) {
    const inst = 1 / Math.max(now - state.lastFrame, 1e-3);
    state.fps = state.fps ? state.fps + C.FPS_EMA_ALPHA * (inst - state.fps) : inst;
  }
  state.lastFrame = now;
  drawHud(
    ctx,
    {
      dabs: detector.dabs,
      halves: detector.halves,
      best: detector.best,
      fps: state.fps,
      meter: detector.meter,
      threshold: detector.threshold,
      cooldown: detector.coolingDown(now),
      muted: audio.muted,
      banner: result.paused,
    },
    s,
    inset,
  );
  for (const line of result.logs) console.log(line);
}

// ---- Controls ------------------------------------------------------------------------------

function updateThreshold() {
  $("thresh").textContent = detector.threshold.toFixed(1);
}

const actions = {
  reset() {
    detector.resetCounters();
    pops.clear();
    toast("Counters reset.");
  },
  mute() {
    const m = audio.toggleMute();
    $("muteBtn").setAttribute("aria-pressed", String(m));
    $("muteBtn").textContent = m ? "Unmute" : "Mute";
  },
  plus() {
    detector.threshold += C.THRESHOLD_STEP;
    updateThreshold();
    console.log(`Threshold: ${detector.threshold.toFixed(1)} shoulders/s`);
  },
  minus() {
    detector.threshold = Math.max(C.THRESHOLD_STEP, detector.threshold - C.THRESHOLD_STEP);
    updateThreshold();
    console.log(`Threshold: ${detector.threshold.toFixed(1)} shoulders/s`);
  },
  debug() {
    state.debug = !state.debug;
    $("debugBtn").setAttribute("aria-pressed", String(state.debug));
  },
  async camera() {
    try {
      await openCamera(state.facing === "user" ? "environment" : "user");
      toast(state.facing === "user" ? "Front camera" : "Back camera");
    } catch (e) {
      toast(cameraError(e));
      await openCamera(state.facing).catch(() => {});
    }
  },
};

$("startBtn").addEventListener("click", start);
$("resetBtn").addEventListener("click", actions.reset);
$("muteBtn").addEventListener("click", actions.mute);
$("plusBtn").addEventListener("click", actions.plus);
$("minusBtn").addEventListener("click", actions.minus);
$("debugBtn").addEventListener("click", actions.debug);
$("camBtn").addEventListener("click", actions.camera);
$("soundInput").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (file) toast(await audio.loadFile(file));
  e.target.value = "";
});

const KEYS = { r: "reset", m: "mute", "+": "plus", "=": "plus", "-": "minus", _: "minus", d: "debug", c: "camera" };
window.addEventListener("keydown", (e) => {
  const a = KEYS[e.key.toLowerCase()];
  if (state.running && a) actions[a]();
});

document.addEventListener("visibilitychange", () => {
  if (!state.running) return;
  if (document.hidden) {
    cancelAnimationFrame(state.raf);
    state.raf = 0;
    audio.suspend();
  } else {
    audio.resume();
    requestWakeLock();
    state.lastFrame = 0;
    if (!state.raf) loop();
  }
});

if (!window.isSecureContext) {
  message("The camera needs a secure page.\nOpen this app over HTTPS (or http://localhost on a computer).");
}
