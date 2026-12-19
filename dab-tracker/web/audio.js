// Sound bank on the Web Audio API: silence-split a single clip, no-repeat, overlap, mute, whoosh.

import { config as C } from "./config.js";

/** Split mono samples (Float32Array) into [start, end) sample ranges at long silences. */
export function splitOnSilence(mono, rate, cfg = C) {
  const frame = Math.max(1, Math.floor((rate * cfg.LOUDNESS_FRAME_MS) / 1000));
  const n = Math.floor(mono.length / frame);
  if (!n) return [];
  const rms = new Float32Array(n);
  let peak = 0;
  for (let i = 0; i < n; i++) {
    let sum = 0;
    for (let j = i * frame; j < (i + 1) * frame; j++) sum += mono[j] * mono[j];
    rms[i] = Math.sqrt(sum / frame);
    peak = Math.max(peak, rms[i]);
  }
  if (peak <= 0) return [];
  const minGap = Math.max(1, Math.round(cfg.MIN_SILENCE_MS / cfg.LOUDNESS_FRAME_MS));
  const segs = [];
  let start = null;
  let quiet = 0;
  for (let i = 0; i < n; i++) {
    if (rms[i] >= cfg.SILENCE_RATIO * peak) {
      if (start === null) start = i;
      quiet = 0;
    } else if (start !== null && ++quiet >= minGap) {
      segs.push([start, i - quiet + 1]);
      start = null;
      quiet = 0;
    }
  }
  if (start !== null) segs.push([start, n - quiet]);
  const pad = Math.floor((rate * cfg.CLIP_PAD_MS) / 1000);
  const lo = (rate * cfg.CLIP_MIN_MS) / 1000;
  const hi = Math.floor((rate * cfg.CLIP_MAX_MS) / 1000);
  const out = [];
  for (const [a, b] of segs) {
    const s0 = Math.max(0, a * frame - pad);
    const s1 = Math.min(mono.length, b * frame + pad, s0 + hi);
    if (s1 - s0 >= lo) out.push([s0, s1]);
  }
  return out;
}

export class AudioBank {
  constructor() {
    this.ctx = null;
    this.clips = [];
    this.muted = false;
    this.last = -1;
    this.playing = [];
    this.source = "";
  }

  /** Must run inside a user gesture (iOS unlock). */
  async unlock() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    this.ctx ??= new AC();
    await this.ctx.resume();
    const b = this.ctx.createBuffer(1, 1, this.ctx.sampleRate);
    const src = this.ctx.createBufferSource();
    src.buffer = b;
    src.connect(this.ctx.destination);
    src.start();
  }

  async loadDefault() {
    if (!this.ctx) return "Audio unavailable in this browser.";
    try {
      const res = await fetch(C.SOUND_FILE);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await this.loadBytes(await res.arrayBuffer(), C.SOUND_FILE.split("/").pop());
    } catch {
      this.#whoosh();
      return "No sound file found; using a synthesized whoosh. Tap Sound to choose a clip.";
    }
  }

  async loadFile(file) {
    if (!this.ctx) return "Audio unavailable in this browser.";
    try {
      return await this.loadBytes(await file.arrayBuffer(), file.name);
    } catch (e) {
      return `Could not read ${file.name}: ${e.message}`;
    }
  }

  async loadBytes(bytes, name) {
    const buf = await this.ctx.decodeAudioData(bytes);
    const mono = new Float32Array(buf.length);
    for (let c = 0; c < buf.numberOfChannels; c++) {
      const d = buf.getChannelData(c);
      for (let i = 0; i < d.length; i++) mono[i] += Math.abs(d[i]) / buf.numberOfChannels;
    }
    const ranges = splitOnSilence(mono, buf.sampleRate);
    const fade = Math.max(1, Math.floor((buf.sampleRate * C.CLIP_FADE_MS) / 1000));
    this.clips = ranges.length
      ? ranges.map(([s0, s1]) => this.#slice(buf, s0, s1, fade))
      : [buf];
    this.last = -1;
    this.source = name;
    return `Loaded ${this.clips.length} sounds from ${name}.`;
  }

  #slice(buf, s0, s1, fade) {
    const out = this.ctx.createBuffer(buf.numberOfChannels, s1 - s0, buf.sampleRate);
    const f = Math.min(fade, Math.floor((s1 - s0) / 2));
    for (let c = 0; c < buf.numberOfChannels; c++) {
      const d = buf.getChannelData(c).slice(s0, s1);
      for (let i = 0; i < f; i++) {
        d[i] *= i / f;
        d[d.length - 1 - i] *= i / f;
      }
      out.copyToChannel(d, c);
    }
    return out;
  }

  #whoosh() {
    const rate = this.ctx.sampleRate;
    const n = Math.floor((rate * C.WHOOSH_MS) / 1000);
    const buf = this.ctx.createBuffer(1, n, rate);
    const d = buf.getChannelData(0);
    let lp = 0;
    let peak = 0;
    for (let i = 0; i < n; i++) {
      lp += 0.12 * (Math.random() * 2 - 1 - lp); // low-passed noise
      d[i] = lp * Math.sin((Math.PI * i) / n) ** 2;
      peak = Math.max(peak, Math.abs(d[i]));
    }
    for (let i = 0; i < n; i++) d[i] *= 0.8 / (peak || 1);
    this.clips = [buf];
    this.source = "whoosh";
  }

  play(dab = false) {
    if (!this.ctx || this.muted || !this.clips.length) return;
    const choices = this.clips.map((_, i) => i).filter((i) => i !== this.last);
    this.last = choices.length ? choices[Math.floor(Math.random() * choices.length)] : 0;
    while (this.playing.length >= C.AUDIO_CHANNELS) this.playing.shift().stop();
    const src = this.ctx.createBufferSource();
    const gain = this.ctx.createGain();
    src.buffer = this.clips[this.last];
    gain.gain.value = dab ? C.DAB_VOLUME : C.HALF_VOLUME;
    src.connect(gain).connect(this.ctx.destination);
    src.onended = () => (this.playing = this.playing.filter((p) => p !== src));
    this.playing.push(src);
    src.start();
  }

  toggleMute() {
    this.muted = !this.muted;
    if (this.muted) for (const p of this.playing.splice(0)) p.stop();
    return this.muted;
  }

  suspend() {
    this.ctx?.suspend();
  }

  resume() {
    this.ctx?.resume();
  }
}
