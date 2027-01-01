"""Where a held bass note of a full mix is really struck again.

A bass often repeats one note through a bar. In a full mix the note model hears
those repeats as one long note, or as pieces it cannot tell from a held note over
a drum: a kick shakes the same low frequencies as a struck string. This looks at
every moment inside a bass note where a new attack is conceivable and weighs how
its own harmonics rise and dip there, what happens between them (the drums), and
what the note model heard. A second look asks whether the bass is struck at the
same place a beat, half a bar and a bar away. Decision trees made by
``scripts/train_bass_strikes.py`` decide; see docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.small_trees import Trees, load_trees, probabilities

BASS_STRIKES_VERSION = "bass-strikes-v3"
Note = tuple[float, float, int, float]  # start, end, MIDI note, strength
Moment = tuple[int, float]  # which held note, and when

_MODEL_PATH = Path(__file__).with_name("models") / f"{BASS_STRIKES_VERSION}.json"
#: A note is struck again from this chance on. A wrong strike in a held note reads worse than a missed one.
LEAST_CHANCE = 0.8
#: Where the line repeats a note already, this much is enough.
_LEAST_REPEATED = 0.4
_RATE, _HOP, _SHORT = 22_050, 256, 1_024
#: The long windows that tell neighbouring harmonics apart, and how many of their bins are looked at.
_LONG, _LOW_BINS = 4_096, 300
_LOWEST_MIDI = 21  # of the model's activations
_SAME_NOTE_GAP = 0.120
_SHORTEST_HELD = 0.160
_FROM_START, _BEFORE_END, _APART = 0.09, 0.05, 0.08
_LEAST_ONSET = 0.2
_TOGETHER = 0.04
_CURVES = 9
FIRST_COUNT = 4 * _CURVES + 15
SECOND_COUNT = FIRST_COUNT + 9


def held_notes(line: Sequence[Note]) -> list[tuple[float, float, int, float, list[float]]]:
    """The bass line with every run of one pitch as one note, and where its pieces were joined."""
    runs: list[list[Any]] = []
    for start, end, midi, strength in sorted(line):
        if runs and runs[-1][2] == midi and start - runs[-1][1] <= _SAME_NOTE_GAP:
            runs[-1][1] = max(end, runs[-1][1])
            runs[-1][3] = max(strength, runs[-1][3])
            runs[-1][4].append(start)
        else:
            runs.append([start, end, midi, strength, []])
    return [tuple(run) for run in runs]


def _levels(audio: np.ndarray, long: int, low_bins: int) -> tuple[np.ndarray, np.ndarray]:
    """Log magnitudes of the low bins over long windows, and four bands over time."""
    def frames(window: int, bins: int) -> np.ndarray:
        framed = np.lib.stride_tricks.sliding_window_view(np.pad(audio, window // 2), window)[::_HOP]
        shape = np.hanning(window + 1)[:-1].astype(np.float32)
        kept = np.empty((len(framed), bins or len(bands)), np.float32)
        for first in range(0, len(framed), 2_000):  # so that a long recording needs little memory
            spectrum = np.abs(np.fft.rfft(framed[first : first + 2_000] * shape, axis=1)).astype(np.float32)
            levels = np.log1p(200 * spectrum * 4 / window)
            kept[first : first + 2_000] = levels[:, :bins] if bins else np.stack([levels[:, low:high].mean(axis=1) for low, high in bands], axis=1)
        return kept

    bin_hz = _RATE / _SHORT
    bands = [(int(1_500 / bin_hz), int(5_000 / bin_hz)), (int(5_000 / bin_hz), int(10_000 / bin_hz)), (1, int(400 / bin_hz))]
    return frames(long, low_bins), frames(_SHORT, 0)


def _curves(levels: tuple[np.ndarray, np.ndarray], midi: int, long: int) -> np.ndarray:
    """Over time: four groups of harmonics, the gaps between them, two bands of noise, the thump and all lows.

    A chord note an octave higher only sounds on the even harmonics, one a
    twelfth higher on every third. The fundamental, the fifth and the seventh
    rise when the bass itself is struck.
    """
    low, bands = levels
    bin_hz, base = _RATE / long, 440.0 * 2 ** ((midi - 69) / 12)

    def at(harmonics: Sequence[int], aside: float = 0.0) -> np.ndarray:
        bins = [min(low.shape[1] - 1, max(1, int(round((harmonic + aside) * base / bin_hz)))) for harmonic in harmonics]
        return np.mean([low[:, place] for place in bins], axis=0)

    thump = low[:, int(45 / bin_hz) : int(90 / bin_hz)].mean(axis=1)
    return np.stack([
        at((1,)), at((5, 7)), at((2, 4, 8)), at((3, 6, 9)), at((2, 3, 4, 5), 0.5), bands[:, 0], bands[:, 1], thump, bands[:, 2],
    ])


def _moments(onsets: np.ndarray, times: np.ndarray, start: float, end: float, joins: Sequence[float]) -> list[float]:
    """Moments in a held note where the model hears something like an attack, or pieces were joined."""
    first, last = np.searchsorted(times, (start + _FROM_START, end - _BEFORE_END))
    first = max(0, first - 1)
    heard = onsets[first : last + 1]
    peaks = [i for i in range(1, len(heard) - 1) if heard[i] >= _LEAST_ONSET and heard[i] >= heard[i - 1] and heard[i] > heard[i + 1]]
    kept: list[float] = []
    for peak in sorted(peaks, key=lambda i: -heard[i]):
        time = float(times[first + peak])
        if all(abs(time - other) >= _APART for other in kept):
            kept.append(time)
    for time in joins:
        if start + _FROM_START < time < end - _BEFORE_END and all(abs(time - other) >= _APART for other in kept):
            kept.append(time)
    return sorted(kept)


def first_signs(
    held: Sequence[tuple[float, float, int, float, list[float]]],
    notes: Sequence[Note],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    audio: np.ndarray,
    *,
    long: int = _LONG,
    low_bins: int = _LOW_BINS,
) -> tuple[list[Moment], np.ndarray]:
    """Every conceivable new attack inside the held notes, and what is heard there."""
    levels = _levels(audio, long, low_bins)
    onset, frame = activations["onset"], activations["note"]
    starts, pitches = np.array([note[0] for note in notes]), np.array([note[2] for note in notes])
    curves: dict[int, np.ndarray] = {}
    moments: list[Moment] = []
    rows = []
    for number, (start, end, midi, _strength, joins) in enumerate(held):
        if end - start < _SHORTEST_HELD:
            continue
        if midi not in curves:
            curves[midi] = _curves(levels, midi, long)
        curve = curves[midi]
        count, pitch = curve.shape[1], midi - _LOWEST_MIDI
        own = onset[:, pitch].astype(float)
        first, last = np.searchsorted(times, (start, end))
        usual = float(np.median(own[first:last])) if last > first else 0.0
        place = lambda time: int(round(time * _RATE / _HOP))  # noqa: E731
        opening = curve[:, np.clip(np.arange(place(start), place(start) + 8), 0, count - 1)].max(axis=1)
        found = _moments(own, times, start, end, joins)
        for order, time in enumerate(found):
            at, index = place(time), int(np.searchsorted(times, time))

            def around(low: int, high: int) -> np.ndarray:
                return curve[:, max(0, min(count - 1, at + low)) : max(1, min(count, at + high))]

            def loudest(values: np.ndarray, low: int, high: int) -> np.ndarray:
                return values[max(0, min(len(values) - 1, index + low)) : max(1, min(len(values), index + high))]

            def struck(steps: int) -> float:
                return float(loudest(onset[:, pitch + steps], -4, 5).max()) if 0 <= pitch + steps < onset.shape[1] else 0.0

            before, earlier = around(-9, -1).min(axis=1), around(-18, -6).mean(axis=1)
            after, later = around(0, 8).max(axis=1), around(6, 14).mean(axis=1)
            following = found[order + 1] if order + 1 < len(found) else end
            together = np.abs(starts - time) < _TOGETHER
            rows.append(np.concatenate([
                after - before, after - opening, later - earlier, before - earlier,
                [
                    own[index] - usual, struck(0), struck(12), struck(7), struck(1),
                    float(loudest(frame[:, pitch], -8, 1).min()), float(loudest(frame[:, pitch], 0, 8).max()),
                    time - start, end - time, min(time - other for other in (start, *found[:order])), following - time,
                    float(any(abs(time - join) < _APART for join in joins)),
                    float(together.sum()), float((together & (pitches > midi) & ((pitches - midi) % 12 == 0)).sum()), midi,
                ],
            ]))
            moments.append((number, time))
    return moments, np.array(rows, dtype=np.float32) if rows else np.zeros((0, FIRST_COUNT), np.float32)


def second_signs(
    held: Sequence[tuple[float, float, int, float, list[float]]], moments: Sequence[Moment], chances: np.ndarray
) -> np.ndarray:
    """Whether the bass is struck at the same place a beat, half a bar and a bar away."""
    if not moments:
        return np.zeros((0, SECOND_COUNT - FIRST_COUNT), np.float32)
    owner, time = np.array([number for number, _time in moments]), np.array([when for _number, when in moments])
    struck = np.concatenate([[note[0] for note in held], time])
    weight = np.concatenate([np.ones(len(held)), chances])
    line = np.zeros(int(struck.max() / 0.01) + 600)
    np.add.at(line, (struck / 0.01).astype(int), weight)
    line = np.minimum(1.2, np.convolve(line, np.exp(-0.5 * (np.arange(-6, 7) / 2.5) ** 2), "same"))
    even = line - line.mean()
    spectrum = np.fft.rfft(even, 2 * len(line))
    alike = np.fft.irfft(spectrum * np.conj(spectrum))[:500] / (even @ even + 1e-9)

    def step(low: float, high: float) -> int:
        choices = np.arange(int(low * 100), int(high * 100))
        return int(choices[np.argmax(alike[choices])])

    def there(moment: np.ndarray) -> np.ndarray:
        return np.array([
            line[max(0, int(round(at / 0.01)) - 3) : int(round(at / 0.01)) + 4].max(initial=0) if at > 0 else 0.0 for at in moment
        ])

    columns = []
    steps = step(0.22, 0.6), step(0.6, 1.3), step(1.4, 4.6)
    for lag in steps:
        columns += [(there(time - lag / 100) + there(time + lag / 100)) / 2, np.full(len(time), alike[lag])]
    columns.append((there(time - 2 * steps[-1] / 100) + there(time + 2 * steps[-1] / 100)) / 2)
    sure = chances > 0.5
    since = np.array([
        at - max([held[number][0], *time[(owner == number) & sure & (time < at - 0.01)]]) for number, at in zip(owner, time)
    ])
    usual = np.diff(np.sort(struck[weight > 0.5]))
    columns.append(np.array([np.mean(np.abs(usual - gap) < _TOGETHER) if len(usual) else 0.0 for gap in since]))
    columns.append(chances)
    return np.stack(columns, axis=1).astype(np.float32)


def struck_line(
    line: Sequence[Note], notes: Sequence[Note], activations: Mapping[str, np.ndarray], times: np.ndarray, audio: np.ndarray
) -> list[Note]:
    """The bass ``line`` with one note for every strike. ``notes`` are all notes heard in the mix.

    Where the line itself repeats a note, that is a strike too, unless it is quite unlikely here; a kick
    drum can break a held note in two.
    """
    held = held_notes(line)
    moments, first = first_signs(held, notes, activations, times, audio)
    cuts: dict[int, list[float]] = {}
    unlikely: dict[int, list[float]] = {}
    if moments:
        model = _model()
        chances = probabilities(model["alone"], first)
        chances = probabilities(model["together"], np.hstack([first, second_signs(held, moments, chances)]))
        for (number, time), chance in zip(moments, chances):
            if chance >= LEAST_CHANCE:
                cuts.setdefault(number, []).append(time)
            elif chance < _LEAST_REPEATED:
                unlikely.setdefault(number, []).append(time)
    struck = []
    for number, (start, end, midi, strength, joins) in enumerate(held):
        repeats = [time for time in joins if all(abs(time - other) >= _APART for other in unlikely.get(number, ()))]
        new = [time for time in cuts.get(number, ()) if all(abs(time - other) >= _FROM_START for other in repeats)]
        edges = [start, *sorted([*repeats, *new]), end]
        struck += [(first_edge, last_edge, midi, strength) for first_edge, last_edge in zip(edges, edges[1:])]
    return sorted(struck)


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != BASS_STRIKES_VERSION or saved["features"] != [FIRST_COUNT, SECOND_COUNT]:
        raise RuntimeError("The bass model does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together")}


__all__ = ["BASS_STRIKES_VERSION", "LEAST_CHANCE", "first_signs", "held_notes", "second_signs", "struck_line"]
