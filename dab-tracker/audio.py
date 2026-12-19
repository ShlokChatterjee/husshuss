"""Sound bank: loading, silence splitting, synthesized whoosh fallback, playback, mute."""

from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import numpy as np

import config

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def split_on_silence(samples: np.ndarray, rate: int, cfg=config) -> list[np.ndarray]:
    """Cut a sample array (frames x channels, or 1-D) into clips at long silences.

    Loudness is RMS over LOUDNESS_FRAME_MS frames; frames under SILENCE_RATIO of the peak
    count as silence; a run of at least MIN_SILENCE_MS splits two clips. Clips get padding,
    short fades, and are kept only if CLIP_MIN_MS..CLIP_MAX_MS long (longer ones are trimmed).
    """
    data = samples if samples.ndim > 1 else samples[:, None]
    mono = np.abs(data.astype(np.float32)).mean(axis=1)
    frame = max(1, int(rate * cfg.LOUDNESS_FRAME_MS / 1000))
    n = len(mono) // frame
    if n == 0:
        return []
    rms = np.sqrt((mono[: n * frame].reshape(n, frame) ** 2).mean(axis=1))
    peak = rms.max()
    if peak <= 0:
        return []
    loud = rms >= cfg.SILENCE_RATIO * peak
    min_gap = max(1, round(cfg.MIN_SILENCE_MS / cfg.LOUDNESS_FRAME_MS))

    segments, start, quiet = [], None, 0
    for i, is_loud in enumerate(loud):
        if is_loud:
            if start is None:
                start = i
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet >= min_gap:
                segments.append((start, i - quiet + 1))
                start, quiet = None, 0
    if start is not None:
        segments.append((start, n - quiet))

    pad = int(rate * cfg.CLIP_PAD_MS / 1000)
    fade = max(1, int(rate * cfg.CLIP_FADE_MS / 1000))
    lo, hi = rate * cfg.CLIP_MIN_MS / 1000, int(rate * cfg.CLIP_MAX_MS / 1000)
    clips = []
    for a, b in segments:
        s0, s1 = max(0, a * frame - pad), min(len(data), b * frame + pad)
        clip = data[s0:s1][:hi].astype(np.float32)
        if len(clip) < lo:
            continue
        ramp = np.linspace(0.0, 1.0, min(fade, len(clip) // 2), dtype=np.float32)[:, None]
        clip[: len(ramp)] *= ramp
        clip[len(clip) - len(ramp) :] *= ramp[::-1]
        clips.append(clip.astype(samples.dtype).reshape(-1, *samples.shape[1:]))
    return clips


def synth_whoosh(rate: int, channels: int = 2, cfg=config, seed: int = 7) -> np.ndarray:
    """Filtered-noise whoosh: low-passed noise with a rise-and-fall envelope, int16."""
    n = int(rate * cfg.WHOOSH_MS / 1000)
    noise = np.random.default_rng(seed).standard_normal(n).astype(np.float32)
    kernel = np.hanning(24).astype(np.float32)
    shaped = np.convolve(noise, kernel / kernel.sum(), mode="same")
    env = np.sin(np.linspace(0, np.pi, n, dtype=np.float32)) ** 2
    wave = shaped * env
    wave = 0.8 * wave / (np.abs(wave).max() or 1.0)
    pcm = (wave * 32767).astype(np.int16)
    return np.repeat(pcm[:, None], channels, axis=1)


class AudioBank:
    def __init__(self, cfg=config, rng: random.Random | None = None):
        self.cfg = cfg
        self.rng = rng or random.Random()
        self.sounds: list = []
        self.muted = False
        self.enabled = False
        self._last = -1
        try:
            import pygame

            self.pg = pygame
            pygame.mixer.pre_init(cfg.MIXER_RATE, -16, 2, cfg.MIXER_BUFFER)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(cfg.AUDIO_CHANNELS)
            self.rate, _, self.channels = pygame.mixer.get_init()
            self.enabled = True
        except Exception as exc:
            print(f"Audio disabled: could not start the sound mixer ({exc}).", file=sys.stderr)

    def _make(self, arr: np.ndarray):
        if arr.ndim == 1:
            arr = arr[:, None]
        if arr.shape[1] != self.channels:
            arr = np.repeat(arr[:, :1], self.channels, axis=1)
        return self.pg.sndarray.make_sound(np.ascontiguousarray(arr.astype(np.int16)))

    def load(self, folder: Path | None = None) -> int:
        if not self.enabled:
            return 0
        sound_file = getattr(self.cfg, "SOUND_FILE", None)
        if folder is None and sound_file and Path(sound_file).is_file():
            folder, files = Path(sound_file).parent, [Path(sound_file)]
        else:
            folder = Path(folder or self.cfg.SOUND_DIR)
            files = (
                sorted(p for p in folder.glob("*") if p.suffix.lower() in self.cfg.SOUND_EXTENSIONS)
                if folder.is_dir()
                else []
            )
        source = None
        try:
            if len(files) > 1:
                self.sounds = [self.pg.mixer.Sound(str(p)) for p in files]
                source = folder.name
            elif len(files) == 1:
                whole = self.pg.mixer.Sound(str(files[0]))
                pieces = split_on_silence(self.pg.sndarray.array(whole), self.rate, self.cfg)
                self.sounds = [self._make(p) for p in pieces] or [whole]
                source = files[0].name
        except Exception as exc:
            print(f"Could not load sounds from {folder}: {exc}", file=sys.stderr)
            self.sounds = []
        if self.sounds:
            print(f"Loaded {len(self.sounds)} sounds from {source}.")
        else:
            self.sounds = [self._make(synth_whoosh(self.rate, self.channels, self.cfg))]
            print(
                f"No sound clips found; using a synthesized whoosh. "
                f"Drop an .mp3/.wav/.ogg you have the rights to into {folder} for the real thing."
            )
        return len(self.sounds)

    def play(self, dab: bool = False) -> None:
        if not self.enabled or self.muted or not self.sounds:
            return
        choices = [i for i in range(len(self.sounds)) if i != self._last] or [0]
        self._last = self.rng.choice(choices)
        channel = self.pg.mixer.find_channel(True)  # steal the oldest if all 8 are busy
        if channel is not None:
            channel.set_volume(self.cfg.DAB_VOLUME if dab else self.cfg.HALF_VOLUME)
            channel.play(self.sounds[self._last])

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted and self.enabled:
            self.pg.mixer.stop()
        return self.muted

    def close(self) -> None:
        if self.enabled:
            self.pg.mixer.quit()
            self.enabled = False
