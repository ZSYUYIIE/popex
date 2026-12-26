"""A made-up singer for training: no voice was recorded, sampled or imitated. Contributor tool.

Sampled instruments hold one tone colour and start on the pitch. A singer slides
into notes, wavers, changes vowels and breathes. This sings a tune that way:
harmonics under the resonances of a vowel, with scoops, glides, vibrato, breath,
consonants and a room, all chosen at random per song. With ``words`` most notes begin with a consonant as loud as
people make them: hisses, stops and breaths, in the frequencies of each.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.signal import butter, sosfilt

RATE = 22_050
# The first four resonances of seven vowels in Hz, as textbooks on speech give them.
VOWELS = {
    "a": (800, 1200, 2500, 3300), "e": (500, 1900, 2550, 3400), "i": (310, 2200, 2950, 3500), "o": (480, 850, 2450, 3250),
    "u": (340, 750, 2350, 3250), "neutral": (540, 1450, 2450, 3350), "ae": (690, 1660, 2490, 3400),
}
#: Consonants: the lowest and highest frequency of their noise, their length in seconds, how much of it they take to
#: swell, and how loud they are beside a vowel.
CONSONANTS = {
    "s": ((4_000, 5_500), (9_000, 15_000), (0.06, 0.17), 0.35, (0.1, 0.7)),
    "sh": ((1_800, 2_600), (6_000, 9_000), (0.06, 0.16), 0.35, (0.1, 0.7)),
    "ch": ((2_000, 3_000), (7_000, 10_000), (0.04, 0.1), 0.03, (0.15, 0.7)),
    "t": ((2_500, 4_000), (8_000, 14_000), (0.01, 0.045), 0.03, (0.1, 0.6)),
    "k": ((1_000, 1_800), (3_500, 6_000), (0.015, 0.05), 0.03, (0.1, 0.5)),
    "p": ((200, 500), (1_500, 3_000), (0.008, 0.03), 0.03, (0.1, 0.5)),
    "f": ((1_000, 2_000), (9_000, 14_000), (0.05, 0.13), 0.4, (0.03, 0.2)),
    "h": ((500, 1_000), (4_000, 7_000), (0.04, 0.12), 0.4, (0.03, 0.2)),
}
WIDTHS, LEVELS = (80, 100, 130, 180), (1.0, 0.6, 0.35, 0.25)


def consonant(choose: np.random.Generator, rate: int) -> np.ndarray:
    """One consonant, as loud as it is beside a vowel of loudness 1."""
    low, high, length, swell, loud = CONSONANTS[choose.choice(list(CONSONANTS), p=(0.24, 0.08, 0.06, 0.2, 0.14, 0.1, 0.08, 0.1))]
    time = np.linspace(0, 1, int(choose.uniform(*length) * rate))
    band = choose.uniform(*low), min(choose.uniform(*high), 0.45 * rate)
    noise = sosfilt(butter(2, band, "bandpass", fs=rate, output="sos"), choose.normal(0, 1, len(time) + 200))[200:]
    noise *= np.minimum(np.clip(time / swell, 0, 1), np.clip((1 - time) / (1 - swell), 0, 1) ** (1.0 if swell > 0.1 else 2.0))
    return noise / (np.sqrt(np.mean(noise**2)) + 1e-9) * choose.uniform(*loud)


def sing(
    tune: Sequence[tuple[float, float, int, int]], choose: np.random.Generator, seconds: float, *, rate: int = RATE, words: bool = False,
) -> np.ndarray:
    """The tune (start, end, pitch, velocity) as one voice. With ``words`` its consonants are those of speech."""
    out = np.zeros(int(seconds * rate) + rate, np.float32)
    size, tilt, waver = choose.uniform(0.9, 1.25), choose.uniform(0.7, 1.3), choose.uniform(0, 45)
    speed, scoops, breath = choose.uniform(4.8, 6.4), choose.uniform(0.1, 0.8), choose.uniform(0.005, 0.05)
    vowels = list(VOWELS.values())
    before, let_go = None, -9.0
    for start, end, pitch, velocity in sorted(tune):
        if start > seconds - 1:
            continue
        end = min(max(end, start + 0.08), seconds)
        length, count = end - start, int((end - start + 0.08) * rate)
        time = np.arange(count) / rate
        cents = np.zeros(count)
        if before is not None and start - let_go < 0.06 and abs(before - pitch) <= 7:
            cents += 100 * (before - pitch) * np.exp(-((time / choose.uniform(0.025, 0.06)) ** 1.5))
        elif choose.random() < scoops:
            cents -= choose.uniform(40, 220) * np.exp(-time / choose.uniform(0.03, 0.07))
        swing = np.clip((time - choose.uniform(0.1, 0.35)) / 0.25, 0, 1)
        cents += waver * swing * np.sin(2 * np.pi * speed * choose.uniform(0.95, 1.05) * time + choose.uniform(0, 6))
        cents += choose.normal(0, 8) + 12 * np.sin(2 * np.pi * choose.uniform(0.3, 1.2) * time + choose.uniform(0, 6))
        pitches = 440 * 2 ** ((pitch - 69) / 12) * 2 ** (cents / 1200)
        phase, base = 2 * np.pi * np.cumsum(pitches) / rate, float(np.median(pitches))
        vowel = later = vowels[choose.integers(len(vowels))]
        if length > 0.5 and choose.random() < 0.35:
            later = vowels[choose.integers(len(vowels))]
        change = np.clip((time - 0.5 * length) / 0.08 + 0.5, 0, 1)
        voice = np.zeros(count)
        for harmonic in range(1, int(min(9000, rate / 2 - 500) // base) + 1):
            first, last = (
                0.02 + sum(level / (1 + ((harmonic * base - place * size) / (width * 1.6)) ** 2)
                           for place, width, level in zip(resonances, WIDTHS, LEVELS))
                for resonances in (vowel, later)
            )
            voice += harmonic**-tilt * (first * (1 - change) + last * change) * np.sin(harmonic * phase + harmonic * 0.7)
        shape = np.clip(time / choose.uniform(0.015, 0.07), 0, 1) * np.clip((length + 0.06 - time) / 0.07, 0, 1)
        shape *= 1 + 0.25 * np.sin(np.pi * np.clip(time / length, 0, 1))
        voice = voice / (np.sqrt(np.mean(voice**2)) + 1e-9) * shape
        air = np.diff(choose.normal(0, 1, count), prepend=0)
        voice += breath * air * shape * 1.5
        if words:
            for at, often in ((start, 0.7), (end, 0.2)):  # the vowel is on the beat, so the first consonant is before it
                if choose.random() < often:
                    noise = consonant(choose, rate)
                    first = max(0, int((at + 0.01) * rate) - (len(noise) if at == start else 0))
                    out[first : first + len(noise)] += (noise * velocity / 100).astype(np.float32)[: len(out) - first]
        elif choose.random() < 0.5:  # a consonant
            burst = int(choose.uniform(0.02, 0.06) * rate)
            voice[:burst] += choose.uniform(0.05, 0.35) * air[:burst] * np.hanning(len(air[:burst]))
        place = int(start * rate)
        voice = voice[: len(out) - place]
        out[place : place + len(voice)] += (voice * (velocity / 100)).astype(np.float32)
        before, let_go = pitch, end
    if choose.random() < 0.7:  # a room
        tail = int(choose.uniform(0.3, 1.0) * rate)
        room = choose.normal(0, 1, tail) * np.exp(-6 * np.arange(tail) / tail)
        room /= np.sqrt((room**2).sum())
        whole = len(out) + tail
        echo = np.fft.irfft(np.fft.rfft(out, whole) * np.fft.rfft(room, whole), whole)[: len(out)]
        out = out + choose.uniform(0.05, 0.3) * echo.astype(np.float32)
    return out


def with_singer(
    music: np.ndarray, tune: Sequence[tuple[float, float, int, int]], choose: np.random.Generator, seconds: float
) -> np.ndarray:
    """``music`` with the tune sung over it, 3 dB softer to 6 dB louder than the rest."""
    voice = sing(tune, choose, seconds + 1)[: len(music)]
    voice = np.pad(voice, (0, len(music) - len(voice)))
    loud = lambda sound: np.sqrt(np.mean(sound**2)) + 1e-9  # noqa: E731
    both = music + voice * loud(music) / loud(voice) * 10 ** (choose.uniform(-3, 6) / 20)
    return (both / max(1.0, float(np.abs(both).max()))).astype(np.float32)
