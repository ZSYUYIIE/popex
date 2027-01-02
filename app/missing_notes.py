"""Notes of a chord that were missed in one strike and heard in the strikes around it.

An accompaniment strikes the same chord again and again. The note model hears four of its notes in one strike and three in
the next, or takes the same note struck again for one that goes on. Here every strike is held against those of the four
seconds before and after it. For each note that they have and it has not, trees made by ``scripts/train_missing_notes.py``
say how likely it is played there too: by how much of it can be heard at that moment, and by how often and in how similar
chords it is struck around it. See docs/struck-notes.md.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from app.played_notes import LEAST_CHANCE, SOFT_CHANCE
from app.small_trees import Trees, load_trees, probabilities
from app.struck_notes import Note

MISSING_NOTES_VERSION = "missing-notes-v1"
_MODEL_PATH = Path(__file__).with_name("models") / f"{MISSING_NOTES_VERSION}.json"
#: Starts this close are one strike; a note this close to a strike belongs to it; strikes this far away are compared.
_STRIKE_SECONDS, _SAME_SECONDS, _AROUND_SECONDS = 0.05, 0.08, 4.0
#: Frames before and after a strike in which its onset is looked for, in which it sounds, and in which it does not sound yet.
_ONSET_FRAMES, _SOUND_FRAMES, _BEFORE_FRAMES = (3, 5), 12, (10, 3)
_LOWEST_PITCH, _PITCHES = 21, 88
#: With fewer notes there is no accompaniment to compare.
_LEAST_NOTES = 10
_INTERVALS = (-24, -19, -12, -7, 7, 12)
_FAR, _NONE = 9.0, 99.0


class Missing(NamedTuple):
    """Places where a note may be missing, and how each looks. ``known`` is the place of an unlikely note heard there, or -1."""

    times: np.ndarray
    pitches: np.ndarray
    known: np.ndarray
    signs: np.ndarray


class _Strike(NamedTuple):
    time: float
    chord: set[int]
    every: set[int]  # the chord, and the notes of tune and bass struck with it
    onset: np.ndarray  # of each pitch
    sound: np.ndarray


def possibly_missing(
    notes: Sequence[Note], written: np.ndarray, chances: np.ndarray, lines: Collection[int],
    activations: Mapping[str, np.ndarray], times: np.ndarray,
) -> Missing | None:
    """Every note that strikes around a strike have and it has not.

    ``written`` tells which notes count as played, ``chances`` how likely each is, and ``lines`` which are tune or bass.
    """
    in_lines = np.zeros(len(notes), dtype=bool)
    in_lines[list(lines)] = True
    written = written | in_lines
    if (written & ~in_lines).sum() < _LEAST_NOTES:
        return None
    start, end, pitch, strength = np.array(notes, dtype=float).T
    pitch = pitch.astype(int)
    onsets, sounds = activations["onset"], activations["note"]
    strikes = []
    for together in _struck_together(start, np.flatnonzero(written)):
        time = float(np.median(start[together]))
        frame = int(np.searchsorted(times, time))
        strikes.append(_Strike(
            time, {int(pitch[index]) for index in together if not in_lines[index]}, {int(pitch[index]) for index in together},
            onsets[max(0, frame - _ONSET_FRAMES[0]) : frame + _ONSET_FRAMES[1]].max(axis=0), sounds[frame : frame + _SOUND_FRAMES].mean(axis=0),
        ))
    of_pitch = {value: np.flatnonzero(pitch == value) for value in np.unique(pitch)}
    places, rows = [], []
    for at, strike in enumerate(strikes):
        around = [other for other in _around(strikes, at) if other.chord]
        possible = sorted({value for other in around for value in other.chord} - strike.every)
        if not possible:
            continue
        frame = int(np.searchsorted(times, strike.time))
        quiet = sounds[max(0, frame - _BEFORE_FRAMES[0]) : max(1, frame - _BEFORE_FRAMES[1])].mean(axis=0)
        likeness = np.array([len(other.every & strike.every) / min(len(other.every), len(strike.every)) for other in around])
        near = np.exp(-np.abs(np.array([other.time for other in around]) - strike.time))
        sides = [
            next(((other, alike) for other, alike in side if (other.time > strike.time) == later), None)
            for later, side in ((False, list(zip(around, likeness))[::-1]), (True, list(zip(around, likeness))))
        ]
        others = np.mean([strike.onset[value - _LOWEST_PITCH] for value in strike.chord]) if strike.chord else 0.0
        for value in possible:
            key = value - _LOWEST_PITCH
            if not 0 <= key < _PITCHES:
                continue
            same = of_pitch[value]
            here = same[np.abs(start[same] - strike.time) < _SAME_SECONDS]
            if written[here].any():
                continue  # it belongs to a strike right beside this one
            held = same[written[same] & (start[same] < strike.time - _SAME_SECONDS) & (end[same] > strike.time + 0.03)]
            has = np.array([value in other.chord for other in around], dtype=float)
            having = [other for other in around if value in other.chord]
            row = [
                chances[here].max() if len(here) else 0.0, strength[here].max() if len(here) else 0.0,
                len(held) > 0, strike.time - start[held].max() if len(held) else _FAR, end[held].max() - strike.time if len(held) else -1.0,
                strike.onset[key], strike.onset[key] / max(1e-3, np.mean([other.onset[key] for other in having])),
                strike.sound[key], strike.sound[key] / max(1e-3, np.mean([other.sound[key] for other in having])),
                quiet[key], strike.sound[key] - quiet[key], others,
                has.mean(), (has * likeness).sum() / max(1e-3, likeness.sum()),
                (has * near * likeness).sum() / max(1e-3, (near * likeness).sum()), (has * likeness).max(), len(having),
            ]
            for side in sides:
                row += [value in side[0].chord, side[1], abs(side[0].time - strike.time)] if side else [-1.0, -1.0, _FAR]
            row += [
                len(strike.chord), len(strike.every), any((value - other) % 12 == 0 for other in strike.every),
                value - min(strike.chord) if strike.chord else _NONE, value - max(strike.chord) if strike.chord else _NONE,
                min(abs(value - other) for other in strike.every), *(value + step in strike.every for step in _INTERVALS),
            ]
            places.append((strike.time, value, here[chances[here].argmax()] if len(here) else -1))
            rows.append(row)
    if not rows:
        return None
    moments, pitches, known = zip(*places)
    return Missing(np.array(moments), np.array(pitches), np.array(known), np.array(rows, dtype=float))


def _struck_together(start: np.ndarray, indexes: np.ndarray) -> list[list[int]]:
    groups: list[list[int]] = []
    for index in indexes[np.argsort(start[indexes], kind="stable")]:
        if groups and start[index] - start[groups[-1][0]] < _STRIKE_SECONDS:
            groups[-1].append(int(index))
        else:
            groups.append([int(index)])
    return groups


def _around(strikes: Sequence[_Strike], at: int) -> list[_Strike]:
    """The strikes around one, without itself, in the order of time."""
    first, last = at, at + 1
    while first > 0 and strikes[at].time - strikes[first - 1].time < _AROUND_SECONDS:
        first -= 1
    while last < len(strikes) and strikes[last].time - strikes[at].time < _AROUND_SECONDS:
        last += 1
    return [*strikes[first:at], *strikes[at + 1 : last]]


def counts_as_played(chances: np.ndarray, sure: int) -> np.ndarray:
    """Which notes are written: of those after the first ``sure`` ones, which were heard softly, more is asked."""
    return chances >= np.where(np.arange(len(chances)) < sure, LEAST_CHANCE, SOFT_CHANCE)


def missing_notes(
    notes: Sequence[Note], sure: int, chances: np.ndarray, lines: Collection[int],
    activations: Mapping[str, np.ndarray], times: np.ndarray,
) -> list[tuple[Note, float]]:
    """The notes that are probably played where they were missed, and how likely each is.

    Some are among ``notes``, and were thought unlikely. Another one is as long and as strong as its pitch usually is in
    the strikes around it.
    """
    written = counts_as_played(chances, sure)
    found = possibly_missing(notes, written, chances, lines, activations, times)
    if found is None:
        return []
    likely = probabilities(_model(), found.signs)
    start, end, pitch, strength = np.array(notes, dtype=float).T
    missed: list[tuple[Note, float]] = []
    for time, value, known, chance in zip(found.times, found.pitches, found.known, likely):
        if chance < SOFT_CHANCE:
            continue
        if known >= 0:
            missed.append((notes[int(known)], float(chance)))
            continue
        if any(note[2] == value and abs(note[0] - time) < _SAME_SECONDS for note, _chance in missed[-2 * _PITCHES :]):
            continue
        like = np.flatnonzero(written & (pitch == value) & (np.abs(start - time) < _AROUND_SECONDS + _STRIKE_SECONDS))
        length = float(np.median(end[like] - start[like]))
        later = start[like][start[like] > time]
        stop = min(time + length, float(later.min())) if len(later) else time + length
        missed.append(((float(time), stop, int(value), float(np.median(strength[like]))), float(chance)))
    return missed


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != MISSING_NOTES_VERSION:
        raise RuntimeError("The model of missing chord notes does not match this version of PopEx.")
    return load_trees(saved)


__all__ = ["MISSING_NOTES_VERSION", "Missing", "counts_as_played", "missing_notes", "possibly_missing"]
