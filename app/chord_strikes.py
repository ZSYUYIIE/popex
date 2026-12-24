"""Where a held chord note is really struck again.

An accompaniment often repeats its chord on every beat. The note model hears the
repeats of a pitch as one long note when it still rings, and a held note whose
sound wavers as several. This joins every run of a pitch, looks at each moment
inside it where a new attack is conceivable, and weighs how the harmonics of the
note dip and rise there, what the model heard, and what the other notes of the
chord do at the same moment: a chord is mostly struck as a whole. A second look
asks how many of the other held notes seem struck too, and whether the chords are
struck at the same place a beat, half a bar and a bar away. Decision trees made by
``scripts/train_chord_strikes.py`` decide; see docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.bass_strikes import held_notes, second_signs as again_signs
from app.small_trees import Trees, load_trees, probabilities

CHORD_STRIKES_VERSION = "chord-strikes-v1"
SOUNDS = ("mix", "stem")
Note = tuple[float, float, int, float]  # start, end, MIDI note, strength
Held = tuple[float, float, int, float, list[float]]
Moment = tuple[int, float]  # which held note, and when

_MODEL_PATH = Path(__file__).with_name("models") / "chord-strikes-v1.json"
#: A note is struck again from this chance on.
LEAST_CHANCE = 0.5
_RATE, _HOP, _WINDOW, _BINS = 22_050, 256, 2_048, 420
_LOWEST_MIDI = 21  # of the model's activations
_SHORTEST_HELD = 0.160
_FROM_START, _BEFORE_END, _APART, _TOGETHER = 0.08, 0.05, 0.07, 0.04
_LEAST_ONSET = 0.12
_LOUD = 0.15  # the loudness of its loud parts every recording is brought to
_CURVES = 7
_OWN = 5 * _CURVES + 13
_OTHERS = 9
FIRST_COUNT = _OWN + _OTHERS
SECOND_COUNT = FIRST_COUNT + 9 + 4


def held_chords(notes: Sequence[Note]) -> list[Held]:
    """Every run of one pitch as one note, and where its pieces were joined."""
    by_pitch: dict[int, list[Note]] = {}
    for note in notes:
        by_pitch.setdefault(note[2], []).append(note)
    return sorted((run for line in by_pitch.values() for run in held_notes(line)), key=lambda run: (run[0], run[2]))


def _even_level(audio: np.ndarray) -> np.ndarray:
    """The recording as loud as every other, so that a quiet and a mastered one are judged alike."""
    parts = audio[: len(audio) // _HOP * _HOP].reshape(-1, _HOP)
    loudness = np.sqrt(np.mean(np.square(parts, dtype=np.float64), axis=1))
    loud = float(np.percentile(loudness, 90)) if len(loudness) else 0.0
    return audio * np.float32(_LOUD / loud) if loud > 1e-6 else audio


def _levels(audio: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Log magnitudes of the bins up to 4.5 kHz, and of the noise above them, over time."""
    framed = np.lib.stride_tricks.sliding_window_view(np.pad(_even_level(audio), _WINDOW // 2), _WINDOW)[::_HOP]
    shape = np.hanning(_WINDOW + 1)[:-1].astype(np.float32)
    bins, noise = [], []
    for first in range(0, len(framed), 2_000):  # so that a long recording needs little memory
        levels = np.log1p(200 * np.abs(np.fft.rfft(framed[first : first + 2_000] * shape, axis=1)).astype(np.float32) * 4 / _WINDOW)
        bins.append(levels[:, :_BINS])
        noise.append(levels[:, 560:].mean(axis=1))
    return np.concatenate(bins), np.concatenate(noise)


def _curves(levels: tuple[np.ndarray, np.ndarray], midi: int) -> np.ndarray:
    """Over time: the first four harmonics, those above, the gaps between them, and the noise."""
    bins, noise = levels
    base = 440.0 * 2 ** ((midi - 69) / 12) / (_RATE / _WINDOW)

    def at(place: float) -> np.ndarray:
        middle = int(round(place * base))
        return bins[:, middle - 1 : middle + 2].max(axis=1) if 1 <= middle < _BINS - 2 else np.zeros(len(bins), np.float32)

    return np.stack([at(1), at(2), at(3), at(4), (at(5) + at(6)) / 2, (at(1.5) + at(2.5)) / 2, noise])


def _moments(own: np.ndarray, times: np.ndarray, held: Held, starts: np.ndarray) -> list[float]:
    """Moments in a held note where an attack is heard, pieces were joined, or other notes start."""
    start, end, _midi, _strength, joins = held
    low, high = start + _FROM_START, end - _BEFORE_END
    first, last = np.searchsorted(times, (low, high))
    heard = own[max(0, first - 1) : last + 1]
    peaks = [i for i in range(1, len(heard) - 1) if heard[i] >= _LEAST_ONSET and heard[i] >= heard[i - 1] and heard[i] > heard[i + 1]]
    kept: list[float] = []
    offered = [float(times[max(0, first - 1) + peak]) for peak in sorted(peaks, key=lambda i: -heard[i])]
    begin, stop = np.searchsorted(starts, (low, high))
    for time in (*offered, *joins, *starts[begin:stop].tolist()):
        if low < time < high and all(abs(time - other) >= _APART for other in kept):
            kept.append(time)
    return sorted(kept)


def first_signs(
    held: Sequence[Held], notes: Sequence[Note], activations: Mapping[str, np.ndarray], times: np.ndarray, audio: np.ndarray
) -> tuple[list[Moment], np.ndarray]:
    """Every conceivable new attack inside the held notes, and what is heard there."""
    levels = _levels(audio)
    onset, frame = activations["onset"], activations["note"]
    starts = np.sort(np.array([note[0] for note in notes]))
    curves: dict[int, np.ndarray] = {}
    moments: list[Moment] = []
    rows = []
    count = len(levels[1])
    for number, run in enumerate(held):
        start, end, midi, strength, joins = run
        if end - start < _SHORTEST_HELD:
            continue
        curve = curves.get(midi)
        if curve is None:
            curve = curves[midi] = _curves(levels, midi)
        pitch = midi - _LOWEST_MIDI
        own = onset[:, pitch].astype(float)
        first, last = np.searchsorted(times, (start, end))
        usual = float(np.median(own[first:last])) if last > first else 0.0
        opened = int(round(start * _RATE / _HOP))
        opening = curve[:, np.clip(np.arange(opened, opened + 8), 0, count - 1)].max(axis=1)
        found = _moments(own, times, run, starts)
        for order, time in enumerate(found):
            at, index = int(round(time * _RATE / _HOP)), int(np.searchsorted(times, time))

            def around(low: int, high: int) -> np.ndarray:
                return curve[:, max(0, min(count - 1, at + low)) : max(1, min(count, at + high))]

            def loudest(values: np.ndarray, low: int, high: int) -> np.ndarray:
                return values[max(0, min(len(values) - 1, index + low)) : max(1, min(len(values), index + high))]

            before, earlier = around(-8, 0).min(axis=1), around(-18, -6).mean(axis=1)
            after, later = around(0, 8).max(axis=1), around(8, 16).mean(axis=1)
            following = found[order + 1] if order + 1 < len(found) else end
            begin, stop = np.searchsorted(starts, (time - _TOGETHER, time + _TOGETHER))
            rows.append(np.concatenate([
                after - before, after - opening, later - earlier, before - earlier, after,
                [
                    float(loudest(own, -3, 4).max()), float(loudest(own, -3, 4).max()) - usual,
                    float(loudest(own, -10, -3).max()), float(loudest(own, 4, 11).max()),
                    float(loudest(frame[:, pitch], -6, 1).min()), float(loudest(frame[:, pitch], 0, 8).max()),
                    time - start, end - time, min(time - other for other in (start, *found[:order])), following - time,
                    float(any(abs(time - join) < _APART for join in joins)), float(stop - begin), float(midi),
                ],
            ]))
            moments.append((number, time))
    if not rows:
        return moments, np.zeros((0, FIRST_COUNT), np.float32)
    alone = np.array(rows, dtype=np.float32)
    return moments, np.hstack([alone, _other_signs(held, moments, alone)])


def _near(times: np.ndarray, order: np.ndarray, time: float) -> np.ndarray:
    first, last = np.searchsorted(times[order], (time - _TOGETHER, time + _TOGETHER))
    return order[first:last]


def _other_signs(held: Sequence[Held], moments: Sequence[Moment], alone: np.ndarray) -> np.ndarray:
    """What the other held notes do at the same moment: their rise, their attack, how many there are."""
    when = np.array([time for _number, time in moments])
    owner = np.array([number for number, _time in moments])
    order = np.argsort(when)
    begun, ended = np.array([run[0] for run in held]), np.array([run[1] for run in held])
    rise, struck = alone[:, :4].mean(axis=1), alone[:, 5 * _CURVES]
    signs = np.zeros((len(moments), _OTHERS), np.float32)
    for row, (number, time) in enumerate(moments):
        others = _near(when, order, time)
        others = others[owner[others] != number]
        sounding = int(((begun < time - _TOGETHER) & (ended > time + _TOGETHER)).sum()) - 1
        signs[row, :3] = sounding, len(others), len(others) / max(1, sounding)
        if len(others):
            signs[row, 3:] = (
                rise[others].mean(), rise[others].max(), struck[others].mean(), struck[others].max(),
                rise[row] - rise[others].mean(), struck[row] - struck[others].mean(),
            )
    return signs


def second_signs(held: Sequence[Held], moments: Sequence[Moment], chances: np.ndarray) -> np.ndarray:
    """How sure the first look was of the other notes here, and of the same place in other beats and bars."""
    if not moments:
        return np.zeros((0, SECOND_COUNT - FIRST_COUNT), np.float32)
    when = np.array([time for _number, time in moments])
    owner = np.array([number for number, _time in moments])
    order = np.argsort(when)
    signs = np.zeros((len(moments), 4), np.float32)
    for row, (number, time) in enumerate(moments):
        others = _near(when, order, time)
        others = others[owner[others] != number]
        if len(others):
            signs[row] = chances[others].mean(), chances[others].max(), chances[others].min(), (chances[others] > 0.5).sum()
    return np.hstack([again_signs(held, moments, chances), signs])


def struck_chords(
    chords: Sequence[Note], notes: Sequence[Note], activations: Mapping[str, np.ndarray], times: np.ndarray, audio: np.ndarray,
    sound: str = "mix", apart: Collection[tuple[float, int]] = (),
) -> list[Note]:
    """The ``chords`` with one note for every strike. ``notes`` are all notes heard in the recording.

    ``apart`` are the start and pitch of notes known to be struck: they stay notes of their own.
    """
    held = held_chords(chords)
    moments, first = first_signs(held, notes, activations, times, audio)
    cuts: dict[int, list[float]] = {}
    if moments:
        model = _model()[sound]
        chances = probabilities(model["alone"], first)
        chances = probabilities(model["together"], np.hstack([first, second_signs(held, moments, chances)]))
        for (number, time), chance in zip(moments, chances):
            if chance >= LEAST_CHANCE:
                cuts.setdefault(number, []).append(time)
    for number, (_start, _end, midi, _strength, joins) in enumerate(held):
        for join in joins:
            if (join, midi) in apart:
                near = [time for time in cuts.get(number, ()) if abs(time - join) >= _APART]
                cuts[number] = sorted([*near, join])
    struck = []
    for number, (start, end, midi, strength, _joins) in enumerate(held):
        edges = [start, *cuts.get(number, ()), end]
        struck += [(first_edge, last_edge, midi, strength) for first_edge, last_edge in zip(edges, edges[1:])]
    return sorted(struck, key=lambda note: (note[0], note[2]))


@lru_cache(maxsize=1)
def _model() -> dict[str, dict[str, Trees]]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != CHORD_STRIKES_VERSION or saved["features"] != [FIRST_COUNT, SECOND_COUNT]:
        raise RuntimeError("The chord strikes model does not match this version of PopEx.")
    return {sound: {look: load_trees(saved[sound][look]) for look in ("alone", "together")} for sound in SOUNDS}


__all__ = [
    "CHORD_STRIKES_VERSION", "LEAST_CHANCE", "SOUNDS", "first_signs", "held_chords", "second_signs", "struck_chords",
]
