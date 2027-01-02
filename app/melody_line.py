"""Which notes of a full mix are the sung or played tune.

The highest note is a fair guess for a lead sheet and a poor one for a song with
piano, where the accompaniment often plays above the voice. A tune also shows in
other ways: it is louder than what sounds with it, held longer, struck less
sharply when it is sung, and it moves in small steps around one register. It also
sounds like itself all through the song: one voice or instrument plays it, with a
tone colour of its own (:mod:`app.note_tones`). And it is played: how likely that is
(:mod:`app.played_notes`) keeps overtones out, and lets soft notes in that the note
model did not trust.

Small decision trees weigh these signs for every note, first by itself and then
twice together with the notes around it that already look like the tune. The set of
notes that do not clash and are likeliest together is the melody. The trees are
made by ``scripts/train_melody_line.py``; see docs/melody-line.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.note_tones import HARMONICS, TONE_COUNT
from app.small_trees import Trees, load_trees, probabilities

MELODY_LINE_VERSION = "melody-line-v8"
Note = tuple[float, float, int, float]  # start, end, MIDI note, strength

_MODEL_PATH = Path(__file__).with_name("models") / f"{MELODY_LINE_VERSION}.json"
# Fewer notes than this say too little about loudness and register.
MIN_CANDIDATES = 24
OVERLAP_SHARE = 0.25  # two notes clash when they share more of the shorter one
_TOGETHER_SECONDS = 0.035
_LONGEST_SECONDS = 4.0
_AROUND_SECONDS, _REACH_SECONDS, _NEXT_SECONDS = 2.0, 6.0, 0.5
# A note less likely than not (from about 35%) still belongs to the
# tune when nothing likelier sounds there: a gap in a melody is worse than one
# note too many.
_LENIENCE = 0.6
# What it costs a line to go on while its last note seems to sound still, in log odds, and how soon it may.
_RINGING_PRICE = 0.5
_APART_SECONDS = 0.06
#: A tune that sounds for less of the song than this is let out step by step, up to this lenience.
LEAST_COVERED, _MOST_LENIENT, _STEP = 0.35, 2.5, 0.1
_LONGEST_COUNTED_SECONDS = 2.0  # one long note is no tune
SIGN_COUNT = 17
#: A note's own tone, and the same against the song's usual note.
FEATURE_COUNT = SIGN_COUNT + 2 * TONE_COUNT
PLACE_COUNT = 5
CONTEXT_COUNT = PLACE_COUNT + 3 + (TONE_COUNT - HARMONICS)
ALONG_COUNT = 13
#: The signs of the tune at the first look, with two more on whether the note is played, and at the second.
TUNE_COUNTS = (FEATURE_COUNT + 2, FEATURE_COUNT + 2 + CONTEXT_COUNT + ALONG_COUNT)
_LINK_SECONDS, _LINK_STEPS, _AGAIN_SECONDS, _WINDOW_SECONDS = 0.15, 4, 4.0, 3.0
# Work on this many notes at a time, so a long song does not need gigabytes.
_BLOCK = 64  # notes compared with all others at a time, so that a long recording needs little memory


def note_signs(notes: Sequence[Note], candidates: Sequence[int], struck: Mapping[tuple[float, int], float], floor: int) -> np.ndarray:
    """Describe each candidate by itself: loudness, length, attack, and what sounds with it."""
    starts, ends, pitch, strength = np.array(notes, dtype=float).T
    lengths = ends - starts
    chosen = np.asarray(candidates, dtype=int)
    usual_strength = float(np.median(strength[chosen]))
    usual_pitch = float(np.median(pitch[chosen]))
    rows = np.empty((len(chosen), SIGN_COUNT))
    for first in range(0, len(chosen), _BLOCK):
        block = chosen[first : first + _BLOCK]
        index = np.arange(len(block))
        start, end, midi, loud, length = (values[block][:, None] for values in (starts, ends, pitch, strength, lengths))
        shared = np.minimum(ends, end) - np.maximum(starts, start)
        near = shared > OVERLAP_SHARE * np.minimum(lengths, length)
        together = np.abs(starts - start) <= _TOGETHER_SECONDS
        near[index, block] = together[index, block] = False
        above, below = near & (pitch > midi), near & (pitch < midi) & (pitch >= floor)
        alone = ~near.any(axis=1)
        loudest = np.where(near, strength, 0.0).max(axis=1)
        gap_below = np.where(below, midi - pitch, np.inf).min(axis=1)
        gap_above = np.where(above, pitch - midi, np.inf).min(axis=1)
        around = np.where(near, lengths, np.nan)
        usual_length = np.array([1.0 if quiet else float(np.nanmedian(row)) for quiet, row in zip(alone, around)])
        attack = np.array([struck.get((notes[note][0], notes[note][2]), 0.5) for note in block])
        loud, length, midi = loud[:, 0], length[:, 0], midi[:, 0]
        held = np.minimum(_LONGEST_SECONDS, length)
        rows[first : first + len(block)] = np.stack(
            [
                np.log(loud / usual_strength),
                np.where(alone, 0.5, np.log(loud / np.maximum(loudest, 1e-3))),
                above.any(axis=1),
                np.minimum(3, above.sum(axis=1)),
                np.minimum(4, np.where(above, shared, 0.0).sum(axis=1) / length),
                np.where(np.isfinite(gap_below), np.minimum(12, gap_below) / 12, 1.2),
                np.where(np.isfinite(gap_above), np.minimum(12, gap_above) / 12, 0.0),
                np.log(held / 0.3),
                np.where(alone, 0.0, np.log(held / np.maximum(0.05, usual_length))),
                np.minimum(4, together.sum(axis=1)),
                np.minimum(4, (together & (pitch >= floor)).sum(axis=1)),
                attack,
                attack - loud,
                (midi - usual_pitch) / 12,
                np.abs(midi - usual_pitch - 4) / 12,
                (near & (pitch == midi[:, None] - 12)).any(axis=1),
                (near & (pitch == midi[:, None] + 12)).any(axis=1),
            ],
            axis=1,
        )
    return rows


def neighbour_signs(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray) -> np.ndarray:
    """Describe how each candidate fits the notes around it that look like the tune."""
    starts, ends, pitch, _strength = np.array([notes[index] for index in candidates], dtype=float).T
    lengths = ends - starts
    rows = np.empty((len(candidates), PLACE_COUNT))
    for first in range(0, len(candidates), _BLOCK):
        part = slice(first, first + _BLOCK)
        index = np.arange(len(starts[part]))
        away = np.abs(starts - starts[part][:, None])
        register = chances * np.exp(-away / _AROUND_SECONDS) * (away < _REACH_SECONDS)
        steps = chances * np.exp(-away / _NEXT_SECONDS)
        shared = np.minimum(ends, ends[part][:, None]) - np.maximum(starts, starts[part][:, None])
        clash = shared > OVERLAP_SHARE * np.minimum(lengths, lengths[part][:, None])
        for weights in (register, steps):
            weights[index, first + index] = 0.0
        clash[index, first + index] = False
        middle = (register * pitch).sum(axis=1) / (register.sum(axis=1) + 1e-6)
        midi = pitch[part]
        jump = np.minimum(12, np.abs(pitch - midi[:, None]))
        rows[part] = np.stack(
            [
                np.abs(midi - middle) / 12,
                (midi - middle) / 12,
                (steps * jump).sum(axis=1) / (steps.sum(axis=1) + 1e-6) / 12,
                np.where(clash, chances, 0.0).max(axis=1),
                chances[part],
            ],
            axis=1,
        )
    return rows


def tone_signs(tones: np.ndarray) -> np.ndarray:
    """Each candidate's tone, and how it differs from the song's usual note."""
    return np.hstack([tones, tones - np.median(tones, axis=0)])


def likeness_signs(tones: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """How much each candidate sounds like the notes that look like the tune, and like those that do not."""
    even = tones / (tones.std(axis=0) + 1e-3)

    def usual(weights: np.ndarray) -> np.ndarray:
        # The tone of the other notes: a note is never compared with itself.
        return (weights @ even - weights[:, None] * even) / (weights.sum() - weights + 1e-6)[:, None]

    tune, rest = even - usual(chances**2), even - usual((1 - chances) ** 2)
    colour = lambda aside: (aside[:, :HARMONICS] ** 2).mean(axis=1, keepdims=True)  # noqa: E731
    nearer = (tune**2).mean(axis=1, keepdims=True) - (rest**2).mean(axis=1, keepdims=True)
    return np.hstack([colour(tune), colour(rest), tune[:, HARMONICS:], nearer])


def signs_along(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray) -> np.ndarray:
    """How much the same pitch looks like the tune elsewhere, and the notes just before, just after and at the same time."""
    starts, ends, pitch, _strength = np.array([notes[index] for index in candidates], dtype=float).T
    order = np.argsort(starts, kind="stable")
    first, last = (np.searchsorted(starts[order], starts + aside) for aside in (-_WINDOW_SECONDS, _WINDOW_SECONDS))
    of_pitch = {value: np.flatnonzero(pitch == value) for value in np.unique(pitch)}
    of_class = {value: np.flatnonzero(pitch % 12 == value) for value in np.unique(pitch % 12)}
    rows = np.zeros((len(candidates), ALONG_COUNT))
    for note, row in enumerate(rows):
        same = of_pitch[pitch[note]]
        same = same[same != note]
        if len(same):
            near = np.exp(-np.abs(starts[same] - starts[note]) / _AGAIN_SECONDS)
            row[:3] = chances[same].mean(), (chances[same] * near).sum() / (near.sum() + 1e-6), len(same)
        else:
            row[:2] = -1.0
        others = order[first[note] : last[note]]
        others = others[others != note]
        likely, since = chances[others], starts[note] - starts[others]
        gap_before, gap_after = starts[note] - ends[others], starts[others] - ends[note]
        jump = np.abs(pitch[others] - pitch[note])
        earlier, later, small = since > _APART_SECONDS, since < -_APART_SECONDS, jump <= _LINK_STEPS
        closeness = np.exp(-jump / _LINK_STEPS)
        sounding = np.minimum(ends[others], ends[note]) - np.maximum(starts[others], starts[note]) > 0.03
        for column, weights in enumerate(
            (
                earlier & small & (np.abs(gap_before) < _LINK_SECONDS), later & small & (np.abs(gap_after) < _LINK_SECONDS),
                closeness * (earlier & (gap_before < 0.6)), closeness * (later & (gap_after < 0.6)),
                sounding & (pitch[others] > pitch[note]), sounding & (pitch[others] < pitch[note]), np.abs(since) < 0.05,
            ),
            start=3,
        ):
            row[column] = (likely * weights).max(initial=0.0)
        row[10], row[11] = likely[np.abs(since) < 1.0].sum(), likely.max(initial=0.0)
        alike = of_class[pitch[note] % 12]
        alike = alike[alike != note]
        row[12] = chances[alike].mean() if len(alike) else -1.0
    return rows


def first_signs(
    notes: Sequence[Note], candidates: Sequence[int], struck: Mapping[tuple[float, int], float], tones: np.ndarray, floor: int
) -> np.ndarray:
    """What is known of each candidate by itself; ``tones`` has a row for every note."""
    return np.hstack([note_signs(notes, candidates, struck, floor), tone_signs(tones[list(candidates)])])


def second_signs(
    notes: Sequence[Note], candidates: Sequence[int], tones: np.ndarray, first: np.ndarray, chances: np.ndarray
) -> np.ndarray:
    """The first signs, and how each candidate fits those that already look like the tune."""
    around = neighbour_signs(notes, candidates, chances)
    return np.hstack([first, around, likeness_signs(tones[list(candidates)], chances)])


def first_tune_signs(
    notes: Sequence[Note],
    candidates: Sequence[int],
    struck: Mapping[tuple[float, int], float],
    tones: np.ndarray,
    floor: int,
    played: np.ndarray | None = None,
    sure: int | None = None,
) -> np.ndarray:
    """:func:`first_signs`, how likely each candidate is played, and whether it is a soft note.

    ``played`` has a value for every note. The first ``sure`` notes are those the note model is sure of.
    """
    chosen = np.asarray(candidates, dtype=int)
    likely = np.ones(len(notes)) if played is None else np.asarray(played, dtype=float)
    soft = chosen >= (len(notes) if sure is None else sure)
    return np.hstack([first_signs(notes, candidates, struck, tones, floor), likely[chosen, None], soft[:, None]])


def second_tune_signs(
    notes: Sequence[Note], candidates: Sequence[int], tones: np.ndarray, first: np.ndarray, chances: np.ndarray
) -> np.ndarray:
    """:func:`second_signs` and :func:`signs_along`."""
    return np.hstack([second_signs(notes, candidates, tones, first, chances), signs_along(notes, candidates, chances)])


def tune_chances(
    notes: Sequence[Note],
    candidates: Sequence[int],
    struck: Mapping[tuple[float, int], float],
    tones: np.ndarray,
    floor: int,
    played: np.ndarray | None = None,
    sure: int | None = None,
) -> np.ndarray:
    """How likely each candidate note is to belong to the tune; ``played`` and ``sure`` as in :func:`first_tune_signs`."""
    model = _model()
    signs = first_tune_signs(notes, candidates, struck, tones, floor, played, sure)
    chances = probabilities(model["alone"], signs)
    # Where two tunes compete, a further look lets the whole song settle on one of them.
    for look in ("together", "again"):
        chances = probabilities(model[look], second_tune_signs(notes, candidates, tones, signs, chances))
    return chances


def likeliest_line(
    notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray, *, lenience: float = _LENIENCE
) -> list[int]:
    """The candidates that are together the likeliest tune, in time order: one note at a time.

    A note often seems to ring on into the next, in a hall or when a chord holds the same pitch. The next note
    can follow all the same, at a price, and the one before ends there.
    """
    sure = np.clip(chances, 1e-6, 1 - 1e-6)
    gains = np.log(sure / (1 - sure)) + lenience
    order = [item for item in sorted(range(len(candidates)), key=lambda item: notes[candidates[item]][:3]) if gains[item] > 0]
    if not order:
        return []
    starts, ends = np.array([notes[candidates[item]][:2] for item in order], dtype=float).T
    best, before = gains[order].copy(), np.full(len(order), -1)
    for number in range(1, len(order)):
        shared = np.minimum(ends[:number], ends[number]) - starts[number]
        rings = shared > OVERLAP_SHARE * np.minimum(ends[:number] - starts[:number], ends[number] - starts[number])
        follows = best[:number] - np.where(rings, _RINGING_PRICE, 0.0)
        follows[rings & (starts[number] - starts[:number] < _APART_SECONDS)] = -np.inf
        last = int(np.argmax(follows))
        if follows[last] > 0:
            best[number] += follows[last]
            before[number] = last
    line, number = [], int(np.argmax(best))
    while number >= 0:
        line.append(candidates[order[number]])
        number = int(before[number])
    return line[::-1]


def full_enough_line(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray, *, lenience: float = _LENIENCE) -> list[int]:
    """:func:`likeliest_line`, with less likely notes as long as the tune is silent for most of the song.

    Where another instrument sounds like the tune, hardly any note of it is likely by itself, while its own notes are
    still likelier than the others.
    """
    line = likeliest_line(notes, candidates, chances, lenience=lenience)
    if not notes:
        return line
    length = max(note[1] for note in notes) - min(note[0] for note in notes)
    while lenience < _MOST_LENIENT and sum(min(notes[index][1] - notes[index][0], _LONGEST_COUNTED_SECONDS) for index in line) < LEAST_COVERED * length:
        lenience = min(_MOST_LENIENT, lenience + _STEP)
        line = likeliest_line(notes, candidates, chances, lenience=lenience)
    return line


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != MELODY_LINE_VERSION or saved["features"] != list(TUNE_COUNTS):
        raise RuntimeError("The melody model does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together", "again")}


__all__ = [
    "MELODY_LINE_VERSION",
    "MIN_CANDIDATES",
    "TUNE_COUNTS",
    "first_signs",
    "first_tune_signs",
    "full_enough_line",
    "likeness_signs",
    "likeliest_line",
    "neighbour_signs",
    "note_signs",
    "second_signs",
    "second_tune_signs",
    "signs_along",
    "tone_signs",
    "tune_chances",
]
