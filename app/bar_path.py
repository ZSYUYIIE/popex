"""Bars of music without drums, also when the player stretches time.

A beat tracker loses or adds a beat when a pianist slows down or hurries, and
from then on every bar line counted from it is off. This module looks at every
tracked pulse for signs that a bar starts there: the harmony moves, a low note
begins, notes are held longer. Small decision trees turn the signs into a
chance. The bars are the likeliest path through the pulses: all of one length,
except that a bar may now and then be a pulse shorter or longer, where the
tracker slipped. Such a bar is divided into its beats again. Songs also put half a
bar before a chorus: in 4/4 a bar may have two beats, at a higher price.

The trees are made by ``scripts/train_bar_starts.py``; see docs/free-bars.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from app import three_or_six as threes
from app.metre_from_notes import note_clues
from app.pulse_level import EIGHTHS, PERHAPS_EIGHTHS, SLOWEST_EIGHTHS_BPM, bars_of_four, pulse_level
from app.repeats import bars_that_repeat, find_repeats
from app.small_trees import Trees, load_trees, probabilities

BAR_PATH_VERSION = "bar-starts-v1"
_MODEL_PATH = Path(__file__).with_name("models") / "bar-starts-v1.json"
FEATURE_COUNT = 49
_AROUND = 8  # pulses looked at on either side
_CLUE_CLIP = 5.0

_BEATS = (2, 3, 4, 5, 7)  # beats per bar that a metre may have
# Pulses per bar that are looked for when the metre is not decided.
_DETECTED = (2, 3, 4, 6, 8)
_EVEN = (2, 4, 8)
_QUARTERS = 4  # beats in a bar of 4/4
_MIN_PULSES = 32
_MIN_NOTES = 40
# Log odds: a lean toward starting a bar, the price of a slip, and a lean
# against bars of two, which sound like halves of a bar of four. A slip is dear: where accents fall against the bar, as
# in a mazurka, two cheap ones would move a few bars by a beat and back again. How sure the bars are is judged at the lower
# price, which leaves more doubt.
_START_LEAN = 1.0
_SLIP_COST, _DOUBTED_SLIP_COST = 7.0, 3.0
# What half a bar of 4/4 costs.
_HALF_BAR_COST = 9.0
# This close to the start or the end, too little music speaks for the other bar lines.
_EDGE_BARS = 5
_TWO_LEAN_PER_PULSE = 0.1
# Bars usually last about 2.2 seconds, and seldom under one or over five.
_USUAL_BAR_SECONDS = 2.2
_BAR_SPREAD = 0.55
_BAR_PRIOR_WEIGHT = 4.0
# The pulses tell the same story several times, so their evidence is not added up in full.
_EVIDENCE_SHARE = 0.25
_PLACE_EVIDENCE_SHARE = 0.5
_MARKED = 1_000.0  # bars moved to a bar line the musician set
_EVEN_SECONDS = 1e-6
_ON_A_BEAT = 0.25
# A tracker can follow the off-beats. The bars are moved by half a pulse when the
# music fits them clearly better there: by this much per usual bar, counting the
# evidence for bar starts and the share of the notes that then fall on a pulse.
_HALF_PULSE_GAIN = 0.15
_ON_PULSE = 0.15


@dataclass(frozen=True, slots=True)
class BarPath:
    """The beats of the bars, and which of them starts the first whole bar."""

    beats: tuple[float, ...]
    first_bar: int
    beats_per_bar: int
    halved: bool  # the tracked pulses were eighths
    perhaps_halved: bool  # they may well be, but are written as beats
    eighths_in_threes: bool  # six eighths grouped three and three: 6/8
    three_or_six: bool  # 3/4 and 6/8 are both likely
    slips: int  # bars in which a pulse was missing or too many
    moved_half: bool  # the tracker had followed the off-beats
    chance: float  # how likely the bar lines are, over every length a bar may have
    place_chance: float  # how likely they are if the bars do have this length
    half_bars: tuple[int, ...] = ()  # the beats that start a bar of two beats


def bar_signs(notes: Sequence[tuple[float, float, int, float]], pulses: int) -> np.ndarray:
    """Describe every pulse by its clues, against the pulses around it. ``notes`` are in pulses."""
    clues = note_clues(notes, pulses)
    clues = np.clip(clues / (np.abs(clues).mean(axis=1, keepdims=True) + 1e-9), 0, _CLUE_CLIP)
    wide = np.pad(clues, ((0, 0), (_AROUND, _AROUND)), mode="edge")

    def shifted(by: int) -> np.ndarray:
        return wide[:, _AROUND + by : _AROUND + by + pulses]

    def surroundings(reach: int) -> np.ndarray:
        return np.mean([shifted(by) for by in range(-reach, reach + 1) if by], axis=0)

    return np.vstack(
        [clues, *(clues - shifted(by) for by in (-1, 1, -2, 2)), clues - surroundings(3), clues - surroundings(_AROUND)]
    ).T


def bar_start_odds(notes: Sequence[tuple[float, float, int, float]], pulses: int) -> np.ndarray:
    """How strongly every pulse looks like the start of a bar, in log odds. ``notes`` are in pulses."""
    chances = np.clip(probabilities(_model(), bar_signs(notes, pulses)), 1e-3, 1 - 1e-3)
    return np.log(chances / (1 - chances))


def find_bars(
    notes: Sequence[tuple[float, float, int, float]],
    pulse_times: Sequence[float],
    *,
    beats: int | None = None,
    pulses_are_beats: bool = False,
    pulses_are_halves: bool = False,
    bar_line_seconds: float | None = None,
    counted: Sequence[str] | None = None,
    half_bars: bool = False,
) -> BarPath | None:
    """The likeliest bars, or ``None`` when there is too little to go by.

    ``notes`` are ``(start, end, midi, weight)`` in pulses. ``beats`` keeps to a
    number of beats per bar that is already decided, ``pulses_are_beats`` to a
    tempo the musician set, ``pulses_are_halves`` to one whose half beats were followed in bars of ``beats``, and ``bar_line_seconds`` to a bar line they set. ``counted`` keeps to music in
    threes, counted in one of these ways of :mod:`app.three_or_six`. ``half_bars`` also looks for bars of two
    beats among bars of four.
    """
    times = np.asarray(pulse_times, dtype=float)
    between = (times[1:] + times[:-1]) / 2
    later = [(start - 0.5, end - 0.5, midi, weight) for start, end, midi, weight in notes]

    def bars(line: float | None, counted: Sequence[str] | None = counted) -> list[tuple[float, BarPath] | None]:
        return [
            _bars_on(of, on, beats=beats, pulses_are_beats=pulses_are_beats, pulses_are_halves=pulses_are_halves, bar_line_seconds=line, counted=counted, half_bars=half_bars)
            for of, on in ((notes, pulse_times), (later, between))
        ]

    found, shifted = bars(None)
    if found is None:
        return None
    moved = shifted is not None and shifted[0] >= found[0] + _HALF_PULSE_GAIN
    if bar_line_seconds is not None and math.isfinite(bar_line_seconds):
        # The musician's bar line lies on a beat they were shown, or it says that the beat is between those.
        before = (shifted if moved else found)[1]
        # Where eighths were followed, the line may also lie on one between two beats, as the 4 of 6/8 does.
        away = min(_away(shown, bar_line_seconds) for shown in (before.beats, *([between if moved else times] if before.halved else [])))
        if before.beats_per_bar == 3:  # the line moves the bars, but not what was counted
            counted = (threes.SIX_EIGHT if before.eighths_in_threes else threes.EIGHTHS if before.halved else threes.QUARTERS,)
        found, shifted = bars(bar_line_seconds, counted)
        moved = shifted is not None and (moved if away <= _ON_A_BEAT else not moved)
        if found is None:
            return None
    return replace(shifted[1], moved_half=True) if moved else found[1]


def bars_fit(notes: Sequence[tuple[float, float, int, float]], beat_times: Sequence[float]) -> tuple[float, int] | None:
    """How well the likeliest bars on these beats, or between them, fit the music, and how many beats they have."""
    times = np.asarray(beat_times, dtype=float)
    between = [(start - 0.5, end - 0.5, midi, weight) for start, end, midi, weight in notes]
    found = [
        _bars_on(of, on, beats=None, pulses_are_beats=True, pulses_are_halves=False, bar_line_seconds=None, counted=None, half_bars=False)
        for of, on in ((notes, beat_times), (between, (times[1:] + times[:-1]) / 2))
    ]
    return max(((fit, path.beats_per_bar) for fit, path in filter(None, found)), default=None)


def _away(times: Sequence[float] | np.ndarray, seconds: float) -> float:
    """How far a moment is from the nearest of these times, in their usual step."""
    return float(np.abs(np.asarray(times) - seconds).min()) / float(np.median(np.diff(times)))


def _bars_on(
    notes: Sequence[tuple[float, float, int, float]],
    pulse_times: Sequence[float],
    *,
    beats: int | None,
    pulses_are_beats: bool,
    pulses_are_halves: bool,
    bar_line_seconds: float | None,
    counted: Sequence[str] | None,
    half_bars: bool,
) -> tuple[float, BarPath] | None:
    """How well the music fits bars on these pulses, and the likeliest of them."""
    pulses = len(pulse_times)
    notes = [note for note in notes if -0.5 < note[0] < pulses - 0.3]
    if pulses < _MIN_PULSES or len(notes) < _MIN_NOTES or beats not in (None, *_BEATS):
        return None
    odds = bar_start_odds(notes, pulses)
    starts = odds + _START_LEAN
    # Pulses in one even row lost no beat on the way, so no bar slips there.
    may_slip = float(np.ptp(np.diff(pulse_times))) > _EVEN_SECONDS
    step = float(np.median(np.diff(pulse_times)))

    level = ""  # not asked

    def in_eighths() -> bool:
        nonlocal level
        level = pulse_level(notes, pulses, step, odds)
        return level == EIGHTHS

    if counted is not None:
        lengths = (3, 6)
    elif beats is None:
        lengths = tuple(length for length in _DETECTED if length < 6 or not pulses_are_beats)
    elif pulses_are_halves:
        lengths = (2 * beats,)
    elif pulses_are_beats:
        lengths = (beats,)
    elif beats == 3:
        lengths = (3, 6)
    else:
        # Bars of two, four and eight pulses fit the same music; the pulse itself says which.
        lengths = (2 * beats if in_eighths() else beats,)
    leans = {
        length: -_BAR_PRIOR_WEIGHT * math.log(length * step / _USUAL_BAR_SECONDS) ** 2 / (2 * _BAR_SPREAD**2)
        - (_TWO_LEAN_PER_PULSE * pulses if length == 2 and beats is None else 0.0)
        for length in lengths
    }
    paths = {length: _likeliest(starts, length, may_slip) for length in lengths}
    length = max(lengths, key=lambda item: paths[item][0] + leans[item])
    if beats is None and not pulses_are_beats and length in _EVEN:
        # Bars of half the length fit nearly as well, so the pulse is judged by itself.
        length = max(
            (2 * _QUARTERS,) if in_eighths() else [item for item in _EVEN if item <= _QUARTERS],
            key=lambda item: paths[item][0] + leans[item],
        )
    if beats is None and length in (2, _QUARTERS) and SLOWEST_EIGHTHS_BPM / 2 <= 60 / step < SLOWEST_EIGHTHS_BPM:
        # These are beats, and slow. Half a bar of four sounds like a bar of two, so the path alone cannot tell.
        eighths = [(2 * start, 2 * end, midi, weight) for start, end, midi, weight in notes if 2 * start > -0.5]
        four = bars_of_four(eighths, 2 * pulses, step / 2, bar_start_odds(eighths, 2 * pulses))
        length = _QUARTERS if four else 2
    six_eight = doubtful = False
    if length in (3, 6) and not (beats and pulses_are_halves) and (counted is not None or not pulses_are_beats):
        # Three eighths of 6/8 sound like a bar of three, so this is judged by itself as well.
        kinds = counted or ((threes.QUARTERS, threes.EIGHTHS) if beats else tuple(threes.KINDS))
        kind, doubtful = threes.in_threes(notes, pulses, step, odds, kinds)
        length, six_eight = threes.KINDS[kind], kind == threes.SIX_EIGHT
    places = paths[length][1]
    if len(places) < 3:
        return None

    if beats is not None:
        per_bar = beats
    else:
        per_bar = {6: 3, 8: 4}.get(length, length)
    halved = length == 2 * per_bar
    half_bars = half_bars and per_bar == _QUARTERS
    if half_bars:
        places = _with_half_bars(notes, starts, length, may_slip)

    if bar_line_seconds is not None and math.isfinite(bar_line_seconds):
        shown, first_bar, _halves = _divided(pulse_times, places, length, per_bar)
        if halved and _away(shown, bar_line_seconds) > _ON_A_BEAT:
            marked = int(np.argmin(np.abs(np.asarray(pulse_times) - bar_line_seconds)))
            step_pulses = (marked - max((place for place in places if place <= marked), default=places[0])) % length
        else:
            beat = (int(np.argmin(np.abs(np.asarray(shown) - bar_line_seconds))) - first_bar) % per_bar
            step_pulses = beat * length // per_bar
        places = _moved(places, step_pulses if 2 * step_pulses <= length else step_pulses - length, length, pulses)
        starts[places] += _MARKED
    likely = _posterior(starts, leans, _EVIDENCE_SHARE, may_slip)
    placed = _posterior(starts, {length: 0.0}, _PLACE_EVIDENCE_SHARE, may_slip, half_bars)
    slips = sum(b - a not in (length, length // 2 if half_bars else length) for a, b in zip(places, places[1:]))
    times, first_bar, halves = _divided(pulse_times, places, length, per_bar)
    on_pulse = sum(abs(note[0] - round(note[0])) < _ON_PULSE for note in notes) / len(notes)
    usual_bars = (pulses - 1) * step / _USUAL_BAR_SECONDS
    fit = (paths[length][0] + leans[length]) / usual_bars + on_pulse
    return fit, BarPath(
        beats=tuple(times),
        first_bar=first_bar,
        beats_per_bar=per_bar,
        halved=halved,
        perhaps_halved=level == PERHAPS_EIGHTHS and not halved,
        eighths_in_threes=six_eight,
        three_or_six=doubtful,
        slips=slips,
        moved_half=False,
        chance=round(float(np.mean(likely[places])), 3),
        place_chance=round(float(np.mean(placed[places])), 3),
        half_bars=tuple(halves),
    )


def _with_half_bars(notes: Sequence[tuple[float, float, int, float]], starts: np.ndarray, length: int, may_slip: bool) -> list[int]:
    """The likeliest bar starts when a bar of 4/4 may also have two beats, and music that comes again has the same bars."""
    path = _likeliest(starts, length, may_slip, half_bars=True)[1]
    steps = {step: -cost for step, cost in _steps(length, may_slip, half_bars=True)}
    path = bars_that_repeat(path, starts, steps, find_repeats(notes, len(starts), length))
    # Near the ends the bars are counted from the music between.
    half, last = length // 2, len(path) - 1
    early = [bar for bar in range(min(_EDGE_BARS, last)) if path[bar + 1] - path[bar] == half]
    if early:
        line = path[early[-1] + 1]
        path = [*range(line % length, line, length), *(place for place in path if place >= line)]
    late = [bar for bar in range(max(0, len(path) - 1 - _EDGE_BARS), len(path) - 1) if path[bar + 1] - path[bar] == half]
    if late:
        path = [*path[: late[0] + 1], *range(path[late[0]] + length, len(starts), length)]
    return path


def _moved(places: Sequence[int], by: int, length: int, pulses: int) -> list[int]:
    """All bars moved by the same few pulses.

    They keep their length, and those in which the tracker slipped stay so.
    """
    moved = [place + by for place in places]
    while moved[0] >= length:
        moved.insert(0, moved[0] - length)
    while moved[-1] + length < pulses:
        moved.append(moved[-1] + length)
    return [place for place in moved if 0 <= place < pulses]


def _steps(length: int, may_slip: bool, half_bars: bool = False, slip_cost: float = _SLIP_COST) -> list[tuple[int, float]]:
    """How far one bar start may be from the next, and what that costs."""
    if half_bars:
        return [*_steps(length, may_slip, slip_cost=slip_cost), (length // 2, -_HALF_BAR_COST)]
    if not may_slip:
        return [(length, 0.0)]
    slipped = (length + 1,) if length < 3 else (length - 1, length + 1)
    return [(length, 0.0), *((step, -slip_cost) for step in slipped)]


def _likeliest(starts: np.ndarray, length: int, may_slip: bool = True, half_bars: bool = False) -> tuple[float, list[int]]:
    """The chain of bar starts with the most evidence, from the first bar to the last."""
    pulses = len(starts)
    best = np.full(pulses, -np.inf)
    before = np.full(pulses, -1)
    for pulse in range(pulses):
        if pulse <= length:
            best[pulse] = starts[pulse]
        for step, cost in _steps(length, may_slip, half_bars):
            if pulse >= step and best[pulse - step] + cost + starts[pulse] > best[pulse]:
                best[pulse] = best[pulse - step] + cost + starts[pulse]
                before[pulse] = pulse - step
    last = max(range(max(0, pulses - length - 1), pulses), key=lambda pulse: best[pulse])
    chain = [last]
    while before[chain[-1]] >= 0:
        chain.append(int(before[chain[-1]]))
    return float(best[last]), chain[::-1]


def _posterior(
    starts: np.ndarray, leans: dict[int, float], share: float, may_slip: bool = True, half_bars: bool = False
) -> np.ndarray:
    """How likely each pulse starts a bar, over every path of the bar lengths in ``leans``.

    Only ``share`` of the evidence counts.
    """
    starts = starts * share
    pulses = len(starts)
    totals, weights = [], []
    for length, lean in leans.items():
        steps = [(step, cost * share) for step, cost in _steps(length, may_slip, half_bars, _DOUBTED_SLIP_COST)]
        ahead, behind = np.full(pulses, -np.inf), np.full(pulses, -np.inf)
        for pulse in range(pulses):
            ways = [0.0] if pulse <= length else []
            ways += [ahead[pulse - step] + cost for step, cost in steps if pulse >= step]
            ahead[pulse] = starts[pulse] + np.logaddexp.reduce(ways)
        for pulse in range(pulses - 1, -1, -1):
            ways = [0.0] if pulse >= pulses - length - 1 else []
            ways += [behind[pulse + step] + cost + starts[pulse + step] for step, cost in steps if pulse + step < pulses]
            behind[pulse] = np.logaddexp.reduce(ways) if ways else -np.inf
        whole = np.logaddexp.reduce(ahead[max(0, pulses - length - 1) :])
        totals.append(ahead + behind - whole)
        weights.append(whole + lean * share)
    shares = np.exp(np.array(weights) - np.logaddexp.reduce(weights))
    return np.sum([part * np.exp(total) for part, total in zip(shares, totals)], axis=0)


def _divided(
    pulse_times: Sequence[float], places: Sequence[int], length: int, per_bar: int
) -> tuple[list[float], int, list[int]]:
    """The beats of every bar, which of them starts the first bar, and which start a bar of two beats.

    A bar in which the tracker slipped is divided evenly.
    """
    per_beat = length // per_bar
    # A smoothed first pulse can lie just before the recording; no beat does.
    lead = [float(pulse_times[pulse]) for pulse in range(places[0] - per_beat, -1, -per_beat) if pulse_times[pulse] >= 0][::-1]
    times: list[float] = []
    halves: list[int] = []
    for first, last in zip(places, places[1:]):
        half = per_bar == _QUARTERS and last - first == length // 2
        if half:
            halves.append(len(lead) + len(times))
        if half or last - first == length:
            times += [float(pulse_times[pulse]) for pulse in range(first, last, per_beat)]
        else:
            times += np.linspace(pulse_times[first], pulse_times[last], per_bar, endpoint=False).tolist()
    times += [float(pulse_times[pulse]) for pulse in range(places[-1], len(pulse_times), per_beat)]
    early = sum(time < 0 for time in times)
    if early:  # the first bar starts on such a pulse, so the song starts inside that bar
        first_bar = ((2 if 0 in halves else per_bar) - early) % per_bar
        return times[early:], first_bar, [start - early for start in halves if start >= early]
    return lead + times, len(lead) % per_bar, halves


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != BAR_PATH_VERSION or saved["features"] != FEATURE_COUNT:
        raise RuntimeError("The bar model does not match this version of PopEx.")
    return load_trees(saved)


__all__ = ["BAR_PATH_VERSION", "BarPath", "bar_signs", "bar_start_odds", "bars_fit", "find_bars"]
