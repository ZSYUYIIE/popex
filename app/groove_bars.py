"""Which beats start the bars of a song in 4/4 with drums, whatever the drummer plays.

A beat tracker finds an even pulse, but not whether it is the beat or its
eighths, nor where the bars start. A plain beat says so by itself: kick on 1 and
3, snare on 2 and 4. With syncopated kicks, sixteenths, a snare on 3 or fills,
no single rule does. This module lays the whole song over one bar for each of
the twelve ways to count it (four or eight pulses, from any of them) and
describes what falls on every sixteenth of that bar: kicks, snares, other drums,
bass notes and all notes, how far the harmony moves on each beat and how much
bars seem to start there. Small decision trees say how likely each way is.
Whether the pulses are eighths is asked stretch by stretch: after half a bar, the
rest of a song would fall on wrong places of one bar.

A tracker can also follow what plays between the beats, such as loud hi-hats.
Its pulses are then half a beat off, and no way to count them is right. So the
song is also counted in pulses twice as fast, half of which lie between the
tracked ones.

The trees are made by ``scripts/train_groove_bars.py``; see docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np

from app.bar_path import bar_start_odds
from app.metre_from_notes import harmony_moves, moves_by_place
from app.pulse_level import LEAST_NOTES, notes_between, stretches
from app.small_trees import Trees, load_trees, probabilities

GROOVE_BARS_VERSION = "groove-bars-v2"
_MODEL_PATH = Path(__file__).with_name("models") / "groove-bars-v2.json"
BEATS_PER_BAR = 4
LENGTHS = (4, 8)  # pulses per bar: the tracker counted the beats, or their eighths
FEATURE_COUNT = 106
_SLOTS = 16
_MIN_PULSES = 32
_MIN_NOTES = 40
#: Pulses are eighths from this lead on, in log odds. A near tie is a slow song nearly always: a drummer in eighths looks much like
#: one in quarters, but not the other way round.
_EIGHTHS_LEAD = -0.75
#: A bossa nova is a near tie too, and is no slow song. Its kick is on every other beat and an eighth before it, all the time:
#: so many of the pairs of beats have both, and so many of the kicks are there.
_BOSSA_PAIRS, _BOSSA_KICKS = 0.6, 0.85
_FITS_NEITHER = -1.25  # the log odds of the better way
#: Fewer are enough to tell only whether the beats or the moments between them carry the music: 20 beats.
_FEWEST_HALVES, _FEWEST_NOTES = 39, 20
# The trees learn from made-up drums and are surer than real songs allow: the log odds count this much.
_EVIDENCE_SHARE = 0.4
# Bars that start between the tracked pulses need to be this much likelier (log odds) than bars that start on them.
_BETWEEN_LEAD = 0.75
_LEAST_CHANCE = 1e-6
#: Sixteenths run when this share of the strokes is on the second and fourth of a beat. Songs whose eighths were tracked as beats
#: have 0.03 at most, and below this tempo nobody takes the beats for eighths.
_RUNNING, _SLOWEST_RUNNING_BPM = 0.12, 110.0


@dataclass(frozen=True, slots=True)
class Heard:
    """What was heard of a song, every time counted in pulses of the tracker."""

    pulses: int
    pulse_seconds: float
    notes: Sequence[tuple[float, float, int, float]]  # start, end, midi, weight
    bass: Sequence[float]
    kicks: Sequence[float]
    snares: Sequence[float]  # and toms
    others: Sequence[float]  # hi-hats and cymbals


@dataclass(frozen=True, slots=True)
class GrooveBars:
    """How a song is counted."""

    pulses_per_beat: int  # 2 when the tracker counted eighths
    first_pulse: int  # the first pulse that starts a bar
    chance: float
    between: bool = False  # the beats lie halfway between the pulses, the first of them half a pulse after ``first_pulse``


def running_sixteenths(strokes: Sequence[float], bpm: float) -> bool:
    """Whether sixteenths run between these beats, so that they are no eighths of a slow song.

    A hi-hat or a double bass drum in sixteenths under a snare on beat 3 alone, as in metal and fast guitar music, looks
    like thirty-seconds of a slow song with a backbeat. Thirty-seconds that run on are rare.
    """
    if bpm < _SLOWEST_RUNNING_BPM or len(strokes) < _MIN_NOTES:
        return False
    return float(np.mean(np.abs(np.asarray(strokes) * 2 % 1 - 0.5) < 0.1)) >= _RUNNING


def find_groove_bars(heard: Heard, *, pulses_are_beats: bool = False, halves: Heard | None = None) -> GrooveBars | None:
    """The likeliest way to count a song in 4/4, or ``None`` with too little to go by.

    ``halves`` is the same song counted in pulses twice as fast, every other one of them a pulse of
    ``heard``. With it, beats between the pulses are found as well.
    """
    if heard.pulses < _MIN_PULSES or len(_inside(heard)) < _MIN_NOTES:
        return None
    between = _between(halves) if halves is not None else None
    if between is not None:
        return between
    ways, odds = _odds(heard)
    if pulses_are_beats:
        kept = [index for index, (length, _first) in enumerate(ways) if length == BEATS_PER_BAR]
        ways, odds = [ways[index] for index in kept], odds[kept]
        level = BEATS_PER_BAR
    else:
        lead = _lead_of_eighths(heard, ways, odds)
        slow = lead > 0 or lead > _EIGHTHS_LEAD and not _bossa(heard.kicks, heard.pulses)
        level = 2 * BEATS_PER_BAR if slow else BEATS_PER_BAR
    best = int(np.argmax([odd if length == level else -np.inf for odd, (length, _first) in zip(odds, ways)]))
    length, first = ways[best]
    return GrooveBars(length // BEATS_PER_BAR, first, _chance(odds, best))


def lead_between(halves: Heard) -> float | None:
    """By how much bars that start between the beats are likelier than bars that start on one, in log odds.

    ``halves`` is a stretch of the song counted in pulses twice as fast, every other one of them a beat, the first one too.
    Both sides stand in the same count, so their odds compare well. ``None`` means too little to go by.
    """
    if halves.pulses < _FEWEST_HALVES or len(_inside(halves)) < _FEWEST_NOTES:
        return None
    ways, odds = _odds(halves)
    beats, others = (
        max(float(odd) for odd, (length, first) in zip(odds, ways) if length > BEATS_PER_BAR and first % 2 == aside) for aside in (0, 1)
    )
    return others - beats


def _lead_of_eighths(heard: Heard, ways: Sequence[tuple[int, int]], odds: np.ndarray) -> float:
    """By how much the likeliest way with eighths leads the likeliest without, in log odds, over all stretches."""
    leads, clear = [], []
    for begin, pulses in stretches(heard.pulses):
        if pulses < heard.pulses:
            stretch = _stretch(heard, begin, pulses)
            if len(stretch.notes) < LEAST_NOTES:
                continue
            ways, odds = _odds(stretch)
        eighths = np.array([length > BEATS_PER_BAR for length, _first in ways])
        leads.append(float(odds[eighths].max() - odds[~eighths].max()))
        clear.append(odds.max() > _FITS_NEITHER)
    # A stretch that fits neither way, as after a lost half beat, says nothing about the tempo.
    leads = [lead for lead, says in zip(leads, clear) if says] or leads
    return sum(leads) / len(leads) if leads else 0.0


def _bossa(kicks: Sequence[float], pulses: int) -> bool:
    """Whether the kick plays on every other pulse and half a pulse before it, as in a bossa nova counted in beats."""
    places = np.round(np.asarray(kicks, dtype=float) * 2)
    if not len(places):
        return False
    found = set(places.tolist())
    return any(
        np.mean([4 * pair + first in found and 4 * pair + first - 1 in found for pair in range(1, pulses // 2)]) >= _BOSSA_PAIRS
        and np.mean(np.isin(places % 4, (first, (first - 1) % 4))) >= _BOSSA_KICKS
        for first in (0, 2)
    )


def _stretch(heard: Heard, begin: int, pulses: int) -> Heard:
    def inside(hits: Sequence[float]) -> list[float]:
        return [hit - begin for hit in hits if -0.5 < hit - begin < pulses - 0.5]

    return Heard(
        pulses=pulses,
        pulse_seconds=heard.pulse_seconds,
        notes=notes_between(heard.notes, begin, pulses),
        bass=inside(heard.bass),
        kicks=inside(heard.kicks),
        snares=inside(heard.snares),
        others=inside(heard.others),
    )


def _between(halves: Heard) -> GrooveBars | None:
    """The bars of a song whose beats lie between the tracked pulses, or ``None`` when they do not clearly.

    ``halves`` is judged stretch by stretch, because a whole song laid over one bar blurs what each of them says clearly.
    """
    leads = [lead_between(_stretch(halves, 2 * begin, 2 * pulses - 1)) for begin, pulses in stretches((halves.pulses + 1) // 2)]
    leads = [lead for lead in leads if lead is not None]
    if not leads or sum(leads) / len(leads) < _BETWEEN_LEAD:
        return None
    ways, odds = _odds(halves)
    off = [length > BEATS_PER_BAR and first % 2 == 1 for length, first in ways]
    best = int(np.argmax(np.where(off, odds, -np.inf)))
    return GrooveBars(1, ways[best][1] // 2, _chance(odds, best), between=True)


def _odds(heard: Heard) -> tuple[list[tuple[int, int]], np.ndarray]:
    """Every way to count the song and its log odds."""
    ways, signs = groove_signs(heard)
    chances = np.clip(probabilities(_model(), signs), _LEAST_CHANCE, 1 - _LEAST_CHANCE)
    return ways, _EVIDENCE_SHARE * np.log(chances / (1 - chances))


def _chance(odds: np.ndarray, best: int) -> float:
    """How likely one way is among all."""
    share = np.exp(odds - odds.max())
    return round(float(share[best] / share.sum()), 3)


def groove_signs(heard: Heard) -> tuple[list[tuple[int, int]], np.ndarray]:
    """Every way to count the song, as ``(pulses per bar, first pulse)``, and a description of each."""
    notes = _inside(heard)
    odds = bar_start_odds(notes, heard.pulses)
    onsets, weights = np.array([note[0] for note in notes]), np.array([note[3] for note in notes])
    voices = [(np.asarray(voice, dtype=float), None) for voice in (heard.kicks, heard.snares, heard.others, heard.bass)]
    changes = {span: harmony_moves(notes, heard.pulses, span) for span in (1, 2, 4, 8)}
    ways, rows = [], []
    for length in LENGTHS:
        bars, beat = heard.pulses / length, length // BEATS_PER_BAR
        filled = [
            np.bincount(np.rint(times / length * _SLOTS).astype(int) % _SLOTS, weights=weight, minlength=_SLOTS) / bars
            for times, weight in (*voices, (onsets, weights))
        ]
        starts = np.array([odds[first::length].mean() for first in range(length)])
        moves = [moves_by_place(changes[span], length) for span in (beat, 2 * beat, 4 * beat)]
        per_bar = [len(voice) / bars for voice in (heard.kicks, heard.snares, heard.others)]
        for first in range(length):
            beats = [(first + step * beat) % length for step in range(BEATS_PER_BAR)]
            opposite = beats[2]
            ways.append((length, first))
            rows.append(np.concatenate([
                *(np.roll(slots, -first * _SLOTS // length) for slots in filled),
                starts[beats], *(move[beats] for move in moves),
                [starts[first] - starts[opposite], *(move[first] - move[opposite] for move in moves)],
                [starts[first] - np.delete(starts, first).max(), math.log(length * heard.pulse_seconds), length, *per_bar],
            ]))  # fmt: skip
    return ways, np.array(rows)


def _inside(heard: Heard) -> list[tuple[float, float, int, float]]:
    return [note for note in heard.notes if -0.5 < note[0] < heard.pulses - 0.3]


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != GROOVE_BARS_VERSION or saved["features"] != FEATURE_COUNT:
        raise RuntimeError("The groove model does not match this version of PopEx.")
    return load_trees(saved)


__all__ = ["BEATS_PER_BAR", "FEATURE_COUNT", "GROOVE_BARS_VERSION", "GrooveBars", "Heard", "find_groove_bars", "groove_signs", "lead_between", "running_sixteenths"]
