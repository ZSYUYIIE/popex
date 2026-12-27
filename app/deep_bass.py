"""The lowest notes of a five-string bass or one tuned down: B0 to Eb1.

The note model hardly hears them. It hears their overtones, so the bass comes out an octave too high or with a
gap. A deep note differs from the note an octave above in its odd harmonics, and from a fifth played on a guitar
in the fundamental and the fifth and seventh harmonic. This looks at every place where overtones of a deep note
begin together and weighs the spectrum there at its harmonics and between them, and how much it rises there,
because a note that rings on is not struck again. A second look also knows how sure the same deep note is
elsewhere in the song and when it last began. Last, the note model must have heard at least one deep note by itself:
under a bass with four strings it hears none, but in a mix finished as in a studio some of its notes sound as if they
were an octave lower. Small decision trees made by ``scripts/train_deep_bass.py`` decide; see docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.small_trees import Trees, load_trees, probabilities

DEEP_BASS_VERSION = "deep-bass-v1"
Note = tuple[float, float, int, float]  # start, end, MIDI note, strength
Place = tuple[float, float, int]  # where a deep note may start and end, and which

LOWEST_MIDI, HIGHEST_MIDI = 23, 27  # B0 to Eb1; from E1 on the note model hears the bass itself
#: A deep note is written from this chance on.
LEAST_CHANCE = 0.8
#: A bass that goes this deep does so more than once or twice. A single such note is rather misheard.
_LEAST_NOTES = 3
#: As many deep notes the note model has heard by itself, in the bass line. It misses most of them, but seldom all.
_LEAST_HEARD = 1
_MODEL_PATH = Path(__file__).with_name("models") / f"{DEEP_BASS_VERSION}.json"
_RATE = 22_050
_HARMONICS = 12
_OVERTONES = (12, 19, 24)  # semitones to the second to fourth harmonic, one of which is heard at least
_HEARD = (0, 12, 19, 24, 28, 31, 34)
_TOGETHER = 0.060
_AFTER_ATTACK, _SHORTEST_LOOK, _LONGEST_LOOK = 0.02, 0.18, 0.45
_BINS = 16_384
_LEAST_WIDTH_HZ, _WIDTH = 2.5, 0.012  # a harmonic is looked for this far around its place
_QUIET = 1e-5
_OWN = [0, 4, 6, 10]  # neither the octave above nor its fifth has these harmonics
_RISE_SECONDS, _RISE_BAND = 0.15, (1_500.0, 5_000.0)  # how long is looked at before and after a new attack
_LONGEST_AGO = 4.0
_SAME_NOTE_GAP = 0.120
SIGN_COUNT = 2 * _HARMONICS + 3 + len(_HEARD) + 2 + 5
CONTEXT_COUNT = SIGN_COUNT + 8


def deep_places(notes: Sequence[Note]) -> list[Place]:
    """Where overtones of a deep note, or the note itself, begin together."""
    found: list[Place] = []
    for midi in range(LOWEST_MIDI, HIGHEST_MIDI + 1):
        near = sorted((start, end, pitch) for start, end, pitch, _strength in notes if pitch - midi in (0, *_OVERTONES))
        while near:
            first = near[0][0]
            together = [note for note in near if note[0] - first <= _TOGETHER]
            lowest = min(together, key=lambda note: note[2])
            found.append((float(np.median([note[0] for note in together])), lowest[1], midi))
            near = near[len(together) :]
    return sorted(found)


def _levels(audio: np.ndarray, start: float, end: float) -> np.ndarray:
    """The spectrum in decibels, after the attack."""
    long = min(_LONGEST_LOOK, max(_SHORTEST_LOOK, end - start - _AFTER_ATTACK))
    return _spectrum(audio, start + _AFTER_ATTACK, long)


def _spectrum(audio: np.ndarray, start: float, seconds: float) -> np.ndarray:
    first = max(0, int(start * _RATE))
    part = audio[first : first + int(seconds * _RATE)]
    if len(part) < _RATE // 20:
        return np.zeros(_BINS // 2 + 1)
    return 20 * np.log10(np.abs(np.fft.rfft(part * np.hanning(len(part)), _BINS)) / len(part) + _QUIET)


def _at(levels: np.ndarray, hz: float) -> float:
    width = max(_LEAST_WIDTH_HZ, _WIDTH * hz)
    first, last = (int(round((hz + aside) * _BINS / _RATE)) for aside in (-width, width))
    return float(levels[max(0, first) : last + 1].max())


def _harmonics(levels: np.ndarray, midi: int) -> tuple[np.ndarray, np.ndarray]:
    """The level at each harmonic, and how far it stands above the middle to the next on either side."""
    base = 440.0 * 2 ** ((midi - 69) / 12)
    at = np.array([_at(levels, base * number) for number in range(1, _HARMONICS + 1)])
    between = np.array([_at(levels, base * (number + 0.5)) for number in range(_HARMONICS + 1)])
    return at, at - (between[:-1] + between[1:]) / 2


def _rises(audio: np.ndarray, start: float, midi: int) -> list[float]:
    """How much louder the note's harmonics and the sounds of a plucked string are after ``start`` than before."""
    after = _spectrum(audio, start + _AFTER_ATTACK, _RISE_SECONDS)
    before = _spectrum(audio, start - _AFTER_ATTACK - _RISE_SECONDS, _RISE_SECONDS)
    base = 440.0 * 2 ** ((midi - 69) / 12)
    rise = np.array([_at(after, base * number) - _at(before, base * number) for number in range(1, _HARMONICS + 1)])
    low, high = (int(hz * _BINS / _RATE) for hz in _RISE_BAND)
    return [rise[_OWN].mean(), rise[1:4].mean(), rise.max(), rise[0], float((after[low:high] - before[low:high]).mean())]


def first_signs(places: Sequence[Place], notes: Sequence[Note], audio: np.ndarray) -> np.ndarray:
    """What is heard at every place."""
    starts = np.array([note[0] for note in notes])
    ends = np.array([note[1] for note in notes])
    pitches = np.array([note[2] for note in notes])
    strengths = np.array([note[3] for note in notes])
    rows = np.empty((len(places), SIGN_COUNT))
    for row, (start, end, midi) in enumerate(places):
        levels = _levels(audio, start, end)
        at, stands = _harmonics(levels, midi)
        aside = [_harmonics(levels, midi + step)[1][_OWN].mean() for step in (-1, 1)]
        sounding = (starts <= start + _TOGETHER) & (ends > start + _TOGETHER)
        heard = [strengths[sounding & (pitches == midi + interval)].max(initial=0.0) for interval in _HEARD]
        rows[row] = [
            *(at - at[1:8].max()), *stands, stands[_OWN].mean(), *aside, *heard, end - start, sum(level > 0 for level in heard),
            *_rises(audio, start, midi),
        ]
    return rows


def second_signs(places: Sequence[Place], signs: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """The same, with how sure deep notes are elsewhere in the song and next to this place."""
    pitches = np.array([place[2] for place in places])
    starts = np.array([place[0] for place in places])
    more = np.empty((len(places), CONTEXT_COUNT - SIGN_COUNT))
    everything = np.sort(chances)[::-1]
    for row, (start, _end, midi) in enumerate(places):
        same = np.sort(np.delete(chances, row)[np.delete(pitches, row) == midi])[::-1]
        rival = chances[(np.abs(starts - start) <= _TOGETHER) & (pitches != midi)].max(initial=0.0)
        earlier = np.flatnonzero((pitches == midi) & (starts < start) & (starts > start - _LONGEST_AGO))
        last = earlier[-1] if len(earlier) else None
        near = chances[(np.abs(starts - start) <= 4.0) & (np.abs(starts - start) > _TOGETHER)]
        more[row] = [
            chances[row], same[:8].mean() if len(same) else 0.0, everything[:20].mean(), rival, near.max(initial=0.0),
            *((start - starts[last], chances[last], places[last][1] - start) if last is not None else (_LONGEST_AGO, 0.0, -_LONGEST_AGO)),
        ]
    return np.hstack([signs, more])


def with_deep_notes(line: Sequence[Note], notes: Sequence[Note], audio: np.ndarray) -> tuple[list[Note], list[Note]]:
    """The bass line with its deep notes, and the notes of the line they took the place of."""
    if sum(note[2] <= HIGHEST_MIDI for note in line) < _LEAST_HEARD:
        return list(line), []
    places = deep_places(notes)
    if not places:
        return list(line), []
    model = _model()
    signs = first_signs(places, notes, audio)
    chances = probabilities(model["together"], second_signs(places, signs, probabilities(model["alone"], signs)))
    return placed(line, places, chances, notes)


def placed(
    line: Sequence[Note], places: Sequence[Place], chances: np.ndarray, notes: Sequence[Note] = (), least: float = LEAST_CHANCE
) -> tuple[list[Note], list[Note]]:
    """The line with the places that are likely enough, the likeliest first where several overlap.

    A deep note is as strong as the strongest of ``notes`` that begins with it.
    """
    kept, removed = list(line), []
    deep: list[Note] = []
    for index in np.argsort(-chances, kind="stable"):
        if chances[index] < least:
            break
        start, end, midi = places[index]
        if any(abs(start - other[0]) <= _TOGETHER for other in deep):
            continue
        there = [note for note in kept if abs(note[0] - start) <= 2 * _TOGETHER or (note[0] < start < note[1] and note[2] - midi in _OVERTONES)]
        if any(note[2] == midi for note in there):
            continue
        begun = [note for note in there if abs(note[0] - start) <= 2 * _TOGETHER]
        for note in begun:
            kept.remove(note)
            removed.append(note)
        for later, until, pitch in places:  # what rings on without a new attack
            if pitch == midi and start < later <= end + _SAME_NOTE_GAP:
                end = max(end, until)
        strength = max((note[3] for note in notes if abs(note[0] - start) <= _TOGETHER), default=float(chances[index]))
        deep.append((start, max([end, *(note[1] for note in begun)]), midi, strength))
    if not deep or len(deep) + sum(note[2] <= HIGHEST_MIDI for note in kept) < _LEAST_NOTES:
        return list(line), []
    whole = sorted([*kept, *deep], key=lambda note: (note[0], note[2]))
    for index, (start, end, midi, strength) in enumerate(whole[:-1]):
        whole[index] = (start, max(start + 0.02, min(end, whole[index + 1][0])), midi, strength)
    return whole, sorted(removed)


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != DEEP_BASS_VERSION or saved["features"] != [SIGN_COUNT, CONTEXT_COUNT]:
        raise RuntimeError("The model of deep bass notes does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together")}


__all__ = ["DEEP_BASS_VERSION", "deep_places", "with_deep_notes"]
