"""What a heard note sounds like: its tone colour, how it dies away and how steadily it holds its pitch.

A sung or bowed note keeps its strength, wavers a little and has its own tone
colour. A piano or guitar note starts loud and fades. These measurements help to
tell which notes of a full mix belong to one voice (:mod:`app.melody_line`).
They are taken from the spectrum at the first eight harmonics of each note, so
other instruments on the same harmonics blur them.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

HARMONICS = 8
#: Eight harmonic levels, fall by the third quarter and by the end, place of the peak, waver and distance from the pitch.
TONE_COUNT = HARMONICS + 5
_RATE, _WINDOW, _HOP = 22_050, 2_048, 256
_SHORTEST_FRAMES = 4
_LONGEST_FRAMES = 4 * _RATE // _HOP  # the first four seconds of a held note say enough
_BLOCK_FRAMES = 40 * _RATE // _HOP
_REACH = 2 ** (0.6 / 12) - 1  # a harmonic is looked for this far around its place
_QUIET = 1e-4
_MOST_CENTS = 60.0


def note_tones(audio: np.ndarray, notes: Sequence[tuple[float, float, int, float]]) -> np.ndarray:
    """One row of ``TONE_COUNT`` measurements per note of ``audio`` (mono, 22,050 Hz); zeros where it is too short."""
    rows = np.zeros((len(notes), TONE_COUNT), dtype=np.float32)
    frames = 1 + len(audio) // _HOP
    spans = {}
    for index, (start, end, _midi, _strength) in enumerate(notes):
        first = max(0, int(start * _RATE / _HOP))
        last = min(frames, max(first + _SHORTEST_FRAMES, int(end * _RATE / _HOP)), first + _LONGEST_FRAMES)
        if last - first >= _SHORTEST_FRAMES:
            spans[index] = first, last
    # In blocks, so that a long recording does not need its whole spectrum at once.
    for block in range(0, frames, _BLOCK_FRAMES):
        here = [index for index, (first, _last) in spans.items() if block <= first < block + _BLOCK_FRAMES]
        if here:
            spectrum = spectrum_of(audio, block, max(spans[index][1] for index in here))
            for index in here:
                first, last = spans[index]
                rows[index] = _tone(spectrum[:, first - block : last - block], notes[index][2])
    return rows


def spectrum_of(audio: np.ndarray, first: int, last: int, window: int = _WINDOW) -> np.ndarray:
    """Magnitudes of frames ``first`` to ``last`` (256 samples apart), each centred on its moment."""
    start, end = first * _HOP - window // 2, (last - 1) * _HOP + window // 2
    piece = audio[max(0, start) : max(0, end)]
    piece = np.pad(piece, (max(0, -start), max(0, end - start - len(piece) - max(0, -start))))
    framed = np.lib.stride_tricks.sliding_window_view(piece, window)[::_HOP]
    shape = np.hanning(window + 1)[:-1].astype(np.float32)
    return np.abs(np.fft.rfft(framed * shape, axis=1)).T.astype(np.float32)


def _tone(spectrum: np.ndarray, midi: int) -> np.ndarray:
    count, bins = spectrum.shape[1], _WINDOW // 2
    middle = slice(count // 5, max(count // 5 + 2, 4 * count // 5))
    base = 440.0 * 2 ** ((midi - 69) / 12) * _WINDOW / _RATE
    levels, cents = np.full((HARMONICS, count), np.log(_QUIET)), np.zeros((HARMONICS, count))
    frame = np.arange(count)
    for harmonic in range(HARMONICS):
        place = base * (harmonic + 1)
        if place > bins - 3:
            break
        reach = max(1.0, place * _REACH)
        low = max(1, int(np.floor(place - reach)))
        around = spectrum[low : int(np.ceil(place + reach)) + 1]
        peak = np.clip(around.argmax(axis=0) + low, 1, bins - 1)
        levels[harmonic] = np.log(around.max(axis=0) + _QUIET)
        # The peak lies between bins: a parabola through its neighbours finds it.
        left, top, right = (np.log(spectrum[peak + step, frame] + 1e-6) for step in (-1, 0, 1))
        aside = 0.5 * (left - right) / np.minimum(-1e-6, left - 2 * top + right)
        cents[harmonic] = 1200 * np.log2((peak + np.clip(aside, -0.5, 0.5)) / place)
    colour = levels[:, middle].mean(axis=1)
    strength = np.logaddexp.reduce(2 * levels[:4], axis=0) / 2
    quarter = max(1, count // 4)
    third = strength[-2 * quarter : -quarter].mean() if count >= 8 else strength[-quarter:].mean()
    # Higher harmonics show the pitch more finely, where they are strong enough.
    clearest = int(np.argmax(colour + 0.35 * np.arange(HARMONICS)))
    held = cents[clearest, count // 5 : max(count // 5 + 3, 4 * count // 5)]
    return np.array([
        *(colour - colour.mean()),
        third - strength[: quarter + 1].max(),
        strength[-quarter:].mean() - strength.max(),
        strength.argmax() / count,
        min(_MOST_CENTS, np.std(held)),
        min(_MOST_CENTS, abs(np.median(held))),
    ], dtype=np.float32)


__all__ = ["HARMONICS", "TONE_COUNT", "note_tones", "spectrum_of"]
