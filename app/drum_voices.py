"""Which drums sound at each onset, told from how the spectrum jumps there.

A drum hit lifts most frequencies of a band at once, while a note lifts only
its own partials. That holds under a full band too, which the balance of the
bands in the mix does not. Each onset is described by how nine bands jump and
ring, and small decision trees give one probability per drum, so a hi-hat is
found together with the kick under it.

The trees are made by ``scripts/train_drum_voices.py`` from generated clips.
No recording is part of them.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

import librosa
import numpy as np


DRUM_VOICES_VERSION = "drum-voices-v1"
KINDS: tuple[str, ...] = ("kick", "snare", "tom", "closed_hihat", "cymbal")

_MODEL_PATH = Path(__file__).with_name("models") / "drum-voices-v1.json"
_SAMPLE_RATE = 44_100
_FFT = 2_048
_HOP = 441
_EDGES = (30, 70, 130, 250, 500, 1_000, 2_000, 4_000, 8_000, 16_000)
_LAG = 3
_RINGS = (3, 8, 20)
# One minute at a time, so a long recording does not need gigabytes.
_BLOCK = 6_000
_LOUDNESS = 0.1
# Never amplify by more than this: a nearly silent drums stem is not a drum kit.
_MAX_GAIN = 100.0
_FLOOR = 1e-5
_MIN_NOVELTY = 0.2
# The jump is seen one frame before the window is centred on the hit.
_OFFSET_SECONDS = 0.010
FEATURE_COUNT = (5 + len(_RINGS)) * (len(_EDGES) - 1)


def drum_onsets(mono: np.ndarray, sample_rate: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return onset times, their strengths (0 to 1) and their descriptions."""
    audio = np.nan_to_num(np.asarray(mono, dtype=np.float32))
    if sample_rate != _SAMPLE_RATE:
        audio = librosa.resample(audio, orig_sr=sample_rate, target_sr=_SAMPLE_RATE)
    level = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64)))) if audio.size else 0.0
    nothing = np.zeros(0), np.zeros(0), np.zeros((0, FEATURE_COUNT))
    if level <= 1e-7:
        return nothing
    audio = audio * min(_MAX_GAIN, _LOUDNESS / level)
    rise, share, power = _bands(audio)
    frames = power.shape[1]
    novelty = share.mean(axis=0) + 0.5 * share[-1]
    peaks = np.array(
        [
            frame
            for frame in range(_LAG, frames)
            if novelty[frame] > _MIN_NOVELTY
            and novelty[frame] == novelty[max(0, frame - 3) : frame + 4].max()
            and novelty[frame] > novelty[frame - 1]
        ],
        dtype=int,
    )
    if not peaks.size:
        return nothing
    jump = np.zeros_like(power)
    jump[:, _LAG:] = np.maximum(0.0, power[:, _LAG:] - power[:, :-_LAG])
    near = np.stack([np.clip(peaks + step, 0, frames - 1) for step in (-1, 0, 1)])
    jumps = _decibels(jump[:, near].max(axis=1)).T
    loudest = np.stack([power[:, np.clip(peaks + step, 0, frames - 1)] for step in range(-1, 4)]).max(axis=0)
    rings = [
        np.clip(_decibels(power[:, np.clip(peaks + after, 0, frames - 1)]) - _decibels(loudest), -30, 0).T / 10
        for after in _RINGS
    ]
    features = np.concatenate(
        [
            np.clip(rise[:, near].max(axis=1).T, -6, 30) / 10,
            share[:, near].max(axis=1).T,
            np.clip(jumps - np.percentile(jumps, 95, axis=0), -40, 3) / 10,
            np.clip(jumps - jumps.max(axis=1, keepdims=True), -60, 0) / 20,
            *rings,
            np.clip(jumps, -90, 0) / 20,
        ],
        axis=1,
    )
    total = _decibels(jump[:, near].max(axis=1).sum(axis=0))
    strengths = np.clip(1.0 + (total - np.percentile(total, 95)) / 40.0, 0.0, 1.0)
    times = np.maximum(0.0, peaks * _HOP / _SAMPLE_RATE - _OFFSET_SECONDS)
    return times, strengths, features


def drum_probabilities(features: np.ndarray) -> np.ndarray:
    """Return one probability per onset and kind, in the order of ``KINDS``."""
    rows = np.asarray(features, dtype=np.float64).reshape(-1, FEATURE_COUNT)
    result = np.zeros((len(rows), len(KINDS)))
    for column, kind in enumerate(KINDS):
        base, trees = _model()[kind]
        score = np.full(len(rows), base)
        for feature, threshold, left, right, value in trees:
            node = np.zeros(len(rows), dtype=int)
            while (inner := left[node] >= 0).any():
                goes_left = rows[np.arange(len(rows)), feature[node]] <= threshold[node]
                node = np.where(inner, np.where(goes_left, left[node], right[node]), node)
            score += value[node]
        result[:, column] = 1.0 / (1.0 + np.exp(-score))
    return result


@lru_cache(maxsize=1)
def _model() -> dict[str, tuple[float, list[tuple[np.ndarray, ...]]]]:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != DRUM_VOICES_VERSION or saved["featureCount"] != FEATURE_COUNT:
        raise RuntimeError("The drum voice model does not match this version of PopEx.")
    return {
        kind: (
            float(saved["voices"][kind]["base"]),
            [
                tuple(np.array(column, dtype=float if index in (1, 4) else int) for index, column in enumerate(tree))
                for tree in saved["voices"][kind]["trees"]
            ],
        )
        for kind in KINDS
    }


def _bands(audio: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the median rise (dB), share of rising bins and power per band and frame."""
    padded = np.pad(audio, _FFT // 2)
    count = 1 + (len(padded) - _FFT) // _HOP
    blocks = []
    for first in range(0, count, _BLOCK):
        lead = min(first, _LAG)
        start = (first - lead) * _HOP
        frames = min(count - first, _BLOCK) + lead
        spectrum = librosa.stft(
            padded[start : start + _FFT + (frames - 1) * _HOP], n_fft=_FFT, hop_length=_HOP, center=False
        )
        blocks.append([part[:, lead:] for part in _block_bands(np.abs(spectrum))])
    rises, shares, powers = (np.concatenate(parts, axis=1) for parts in zip(*blocks))
    return rises, shares, powers


def _block_bands(spectrum: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    levels = 20.0 * np.log10(spectrum * (4.0 / _FFT) + _FLOOR)
    frequencies = librosa.fft_frequencies(sr=_SAMPLE_RATE, n_fft=_FFT)
    rises, shares, powers = [], [], []
    for low, high in zip(_EDGES, _EDGES[1:]):
        band = levels[(frequencies >= low) & (frequencies < high)]
        before = band
        if len(band) > 4:
            # A gliding or vibrating note moves to a neighbouring bin; that is no new sound.
            padded = np.pad(band, ((1, 1), (0, 0)), mode="edge")
            before = np.maximum(np.maximum(padded[:-2], band), padded[2:])
        rise = np.zeros_like(band)
        rise[:, _LAG:] = band[:, _LAG:] - before[:, :-_LAG]
        rises.append(np.median(rise, axis=0))
        shares.append((rise > 6.0).mean(axis=0))
        powers.append(np.power(10.0, band / 10.0).sum(axis=0, dtype=np.float64))
    return np.array(rises), np.array(shares), np.array(powers)


def _decibels(power: np.ndarray) -> np.ndarray:
    return 10.0 * np.log10(power + 1e-9)


__all__ = ["DRUM_VOICES_VERSION", "FEATURE_COUNT", "KINDS", "drum_onsets", "drum_probabilities"]
