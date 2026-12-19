"""Silence splitting and the whoosh fallback (pure numpy, no audio device needed)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio import split_on_silence, synth_whoosh  # noqa: E402

RATE = 44100


def tone(ms, freq=440.0):
    t = np.arange(int(RATE * ms / 1000)) / RATE
    return (0.5 * 32767 * np.sin(2 * np.pi * freq * t)).astype(np.int16)


def gap(ms):
    return np.zeros(int(RATE * ms / 1000), np.int16)


def stereo(x):
    return np.repeat(x[:, None], 2, axis=1)


def test_splits_tone_with_gaps_into_clips():
    track = np.concatenate(
        [gap(100), tone(300), gap(200), tone(250), gap(150), tone(400), gap(300)]
    )
    clips = split_on_silence(stereo(track), RATE)
    assert len(clips) == 3
    lengths = [len(c) / RATE * 1000 for c in clips]
    for got, want in zip(lengths, (300, 250, 400), strict=True):
        assert want <= got <= want + 60  # padding + frame rounding
    assert clips[0].shape[1] == 2 and clips[0].dtype == np.int16
    assert abs(int(clips[0][0, 0])) < 2000  # faded in


def test_short_gap_does_not_split():
    track = np.concatenate([tone(200), gap(60), tone(200)])
    assert len(split_on_silence(stereo(track), RATE)) == 1


def test_drops_too_short_and_trims_too_long():
    track = np.concatenate([tone(40), gap(200), tone(2500), gap(200)])
    clips = split_on_silence(stereo(track), RATE)
    assert len(clips) == 1
    assert len(clips[0]) == int(RATE * 1.5)


def test_silent_input_gives_no_clips():
    assert split_on_silence(stereo(gap(500)), RATE) == []


def test_whoosh_is_180ms_stereo_int16():
    w = synth_whoosh(RATE)
    assert w.shape == (int(RATE * 0.18), 2) and w.dtype == np.int16
    assert np.abs(w).max() > 10000
