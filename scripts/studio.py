"""Finish played songs the way a studio, a stage or a poor copy does, for training and measuring. Contributor tool.

A synthesizer plays every part dry, clean and evenly loud. In a recording a guitar is distorted, a voice doubled,
everything stands in some room, and the whole is squeezed to be loud. :func:`part` treats one instrument and
:func:`master` the sum, all chosen at random. No note moves by more than a few milliseconds.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt


def _bell(audio: np.ndarray, rate: int, hertz: float, decibels: float, width: float) -> np.ndarray:
    """A tone control: louder or softer around one frequency (R. Bristow-Johnson's equalizer)."""
    turn, gain = 2 * np.pi * hertz / rate, 10 ** (decibels / 40)
    slope = np.sin(turn) / (2 * width)
    over, under = np.array([1 + slope * gain, -2 * np.cos(turn), 1 - slope * gain]), np.array([1 + slope / gain, -2 * np.cos(turn), 1 - slope / gain])
    return sosfilt(np.concatenate([over, under])[None] / under[0], audio)


def tone(audio: np.ndarray, rate: int, pick: np.random.Generator, most: float) -> np.ndarray:
    """Up to four tone controls of up to ``most`` dB."""
    for _ in range(pick.integers(1, 5)):
        audio = _bell(audio, rate, float(np.exp(pick.uniform(np.log(80), np.log(min(9_000, 0.4 * rate))))), pick.uniform(-most, most), pick.uniform(0.5, 2.0))
    return audio


def room(audio: np.ndarray, rate: int, pick: np.random.Generator, seconds: float, share: float) -> np.ndarray:
    """Sound that comes back from walls: noise that fades, the highs first. ``share`` is its loudness beside the sound."""
    time = np.arange(int(seconds * rate)) / rate
    walls = pick.standard_normal(len(time)) * np.exp(-6.9 * time / seconds)
    walls = sosfilt(butter(1, pick.uniform(2_000, 8_000), fs=rate, output="sos"), walls)
    walls[: int(pick.uniform(0.002, 0.03) * rate)] = 0
    around = fftconvolve(audio, walls)[: len(audio)]
    return audio + around * share * _level(audio) / max(1e-9, _level(around))


def squeezed(audio: np.ndarray, rate: int, pick: np.random.Generator) -> np.ndarray:
    """A compressor: what is louder than usual is turned down, and comes back within a fraction of a second."""
    step = max(1, rate // 200)
    level = np.sqrt(np.add.reduceat(audio**2, np.arange(0, len(audio), step)) / step) + 1e-6
    limit, less, back = np.median(level) * pick.uniform(0.5, 1.5), 1 - 1 / pick.uniform(1.5, 5), np.exp(-1 / (200 * pick.uniform(0.05, 0.4)))
    held, now = np.empty(len(level)), 0.0
    for index, value in enumerate(level):
        now = max(value, back * now)
        held[index] = now
    gain = np.minimum(1.0, limit / held) ** less
    return audio * np.interp(np.arange(len(audio)), np.arange(len(gain)) * step, gain)


def part(audio: np.ndarray, rate: int, pick: np.random.Generator, *, drums: bool = False) -> np.ndarray:
    """One instrument as it reaches the mixing desk, mono. ``drums`` keep their highs and are not doubled."""
    if _level(audio) <= 0:
        return audio
    audio = audio / _level(audio)
    if pick.random() < 0.35:  # an amplifier: from warm to distorted
        audio = np.tanh(np.exp(pick.uniform(np.log(0.3), np.log(8))) * audio)
        if not drums:
            audio = sosfilt(butter(2, pick.uniform(3_500, 9_000), fs=rate, output="sos"), audio)
    if pick.random() < 0.8:
        audio = tone(audio, rate, pick, 8)
    if not drums and pick.random() < 0.25:  # played twice, or a chorus: the second a little later and beside the pitch
        slow, deep, late = pick.uniform(0.2, 2.0), pick.uniform(0.0005, 0.003), pick.uniform(0.008, 0.025)
        time = np.arange(len(audio)) / rate
        audio = audio + pick.uniform(0.3, 0.9) * np.interp(time - late - deep * np.sin(2 * np.pi * slow * time), time, audio, left=0.0)
    if not drums and pick.random() < 0.15:  # an echo
        late, softer = int(pick.uniform(0.15, 0.5) * rate), 10 ** (pick.uniform(-20, -9) / 20)
        dry = audio.copy()
        for turn in range(1, 4):
            audio[late * turn :] += softer**turn * dry[: max(0, len(dry) - late * turn)]
    if pick.random() < 0.7:
        audio = room(audio, rate, pick, pick.uniform(0.3, 2.2), 10 ** (pick.uniform(-24, -7) / 20))
    if pick.random() < 0.4:
        audio = squeezed(audio, rate, pick)
    return audio / _level(audio)


def master(audio: np.ndarray, rate: int, pick: np.random.Generator) -> np.ndarray:
    """The whole song as it is sold, streamed or copied, mono."""
    audio = audio / max(1e-9, _level(audio))
    if pick.random() < 0.6:
        audio = tone(audio, rate, pick, 4)
    if pick.random() < 0.3:
        audio = room(audio, rate, pick, pick.uniform(0.3, 1.8), 10 ** (pick.uniform(-22, -10) / 20))
    if pick.random() < 0.7:
        audio = squeezed(audio, rate, pick)
    if pick.random() < 0.6:  # made loud
        audio = np.tanh(pick.uniform(0.2, 0.9) * audio / max(1e-9, _level(audio)))
    highest = pick.uniform(7_000, 16_000)
    if highest < 0.45 * rate:
        audio = sosfilt(butter(6, highest, fs=rate, output="sos"), audio)
    audio = 0.9 * audio / np.abs(audio).max()
    return audio + pick.normal(0, 10 ** (pick.uniform(-90, -55) / 20), len(audio))


def _level(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(audio)))) if len(audio) else 0.0


__all__ = ["master", "part", "room", "squeezed", "tone"]
