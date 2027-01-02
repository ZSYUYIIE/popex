"""Chords of jazz, fusion and guitar music, where a seventh is the rule and the root may be in the bass alone.

A pianist who plays with a bass leaves the root out: Dm9 is F, A, C and E over a walking D, and what sounds above the bass is a plain Fmaj7. A reader that learned from
pop, where the root is doubled, writes that. Here the third and the seventh come from the accompaniment, as jazz players
voice them, and the root from where the bass stands when the chord begins. Between those places the bass walks over
other notes of the chord, which say little. Ninths and thirteenths are allowed above a chord and not written.

Four kinds of song are read this way: those whose bass walks, those where most chords are known to have a seventh, those
where the other reading seems to miss the roots, and of those whose sevenths are in the tune, as in music for one guitar, only the sevenths. See docs/audio-chords.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from app.chord_sevenths import HeardNote, Triad, pitch_classes

WALKING_CHORDS_VERSION = "walking-chords-v7"
#: What is written after the root, and the notes above it.
KINDS = {"maj7": (0, 4, 7, 11), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "m7b5": (0, 3, 6, 10), "": (0, 4, 7), "m": (0, 3, 7)}
STATES = tuple((root, kind) for root in range(12) for kind in KINDS)
#: A bass walks when this share of the beats starts with a bass note, so many of these differ from the one before, and so
#: many bass notes start on a beat at all. In pop at most 0.73 of them differ, in fusion at most 0.56 start on a beat.
LEAST_HELD, LEAST_MOVING, LEAST_ON_THE_BEAT, LEAST_BEATS = 0.5, 0.82, 0.7, 32
#: What a note of the chord is worth above the bass, for the whole of a beat: the third and seventh name it.
_NAMING, _PLAIN, _COLOUR, _FOREIGN, _CLASH = 1.0, 0.6, 0.1, -0.3, -1.0
#: A seventh that is not heard is not written: this is what it has to be worth.
_A_SEVENTH = 0.06
_LITTLE_BESIDE = 0.5
_TUNE = 0.25  # the tune leaves the chord often
#: The bass on the root at the start of a bar and in its middle, on any other note of the chord, and on a strange one.
_ROOT_FIRST, _ROOT_MIDDLE, _CHORD_TONE, _STRANGE = 2.0, 0.8, 0.2, -0.6
#: What a new chord costs on the first beat, in the middle of a bar and elsewhere.
_CHANGE_FIRST, _CHANGE_MIDDLE, _CHANGE_ELSEWHERE = 0.6, 1.2, 5.0
#: Over a walking bass, a root that sounds no louder than this in the whole bar makes its chords worth so much less on every beat.
_ROOT_HEARD, _ROOT_ABSENT = 0.1, 0.5
#: Over a walking bass, this much less for the changes that jazz makes most: to the dominant a fifth below a minor chord, from a
#: dominant to any chord a fifth below, and to other chords a fifth below. No change costs less than the least.
_TO_A_DOMINANT, _FROM_A_DOMINANT, _A_FIFTH_DOWN, _LEAST_CHANGE = 0.5, 0.4, 0.1, 0.05
#: Chances are as honest as this makes them, see docs/audio-chords.md.
_SURENESS = 4.0
#: Most chords of a song have a seventh from this share of the time on. In 34 pop songs it is 0.40 at most, in fusion 0.63 at least.
MOST_SEVENTHS = 0.55
#: The sevenths alone are taken from here when the roots agree for this share of the time.
ROOTS_AGREE = 0.85
#: A minor ninth without its root sounds like a minor chord a fifth above, and a major ninth like a major one. Where the two readings of a song differ in the root,
#: and half of the time so, this one is right, when it finds sevenths nearly everywhere and is sure, or
#: when they differ so most of the time. In pop and rock they differ by a third mostly, between C and Am7, and the other one is right.
_A_FIFTH_ABOVE, _MOSTLY_ABOVE, _ALL_SEVENTHS, _SURE, _LEAST_AGREED, _LEAST_DIFFERENT = 0.5, 0.7, 0.8, 0.6, 0.35, 0.04
#: Less will do where the accompaniment plays sevenths to the chords of the other reading too: so loud beside its loudest note, on
#: average. In hip-hop that is 0.19 and more. Pop whose chords go up a fifth in every bar, from C to G, has 0.04.
_OFTEN_ABOVE, _MANY_SEVENTHS, _AGREED_AT_ALL, _SEVENTHS_PLAYED = 0.4, 0.6, 0.25, 0.12
_BASS, _ABOVE, _LINE = frozenset({"bass", "mix_bass"}), frozenset({"other", "mix_chords"}), frozenset({"vocals", "mix_melody", "full_mix"})


def _worth(kind: str) -> np.ndarray:
    """What every note above the root is worth for a chord of this kind."""
    worth, tones = np.full(12, _CLASH), KINDS[kind]
    colours, foreign = {"maj7": ((2, 9), ()), "7": ((2, 9), (1, 3, 8)), "m7b5": ((5,), (2, 9))}.get(kind, ((2, 5), (9,)) if kind.startswith("m") else ((2, 9), ()))
    worth[list(colours)], worth[list(foreign)] = _COLOUR, _FOREIGN
    worth[[tones[0], tones[2]]], worth[tones[1]] = _PLAIN, _NAMING
    if len(tones) > 3:
        worth[tones[3]] = _NAMING
    return worth


def _bass_on_the_beats(notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]]) -> tuple[np.ndarray, list[int | None]]:
    """How surely each pitch class starts on each beat in the bass, and the surest note there; nothing if few start on beats.

    A bass that waits for the kick, as in dance music, starts halfway through its beats. Those count as its beats then.
    """
    begins = np.array([begin for begin, _end in edges])
    step = float(np.median([end - begin for begin, end in edges]))
    starts = np.array([note.start for note in notes if note.source in _BASS and not note.echo])
    halfway = np.array([(begin + end) / 2 for begin, end in edges])
    if len(starts) and np.mean(np.abs(starts[:, None] - halfway).min(axis=1) < 0.25 * step) >= LEAST_ON_THE_BEAT:
        begins = halfway
    levels, surest = np.zeros((len(edges), 12)), [None] * len(edges)
    near = total = 0
    for note in notes:
        if note.source in _BASS and not note.echo:
            beat = int(np.argmin(np.abs(begins - note.start)))
            total += 1
            if abs(begins[beat] - note.start) < 0.25 * step:
                near += 1
                if note.confidence > levels[beat].max():
                    surest[beat] = note.midi
                levels[beat, note.midi % 12] = max(levels[beat, note.midi % 12], note.confidence)
    return levels, surest if near >= LEAST_ON_THE_BEAT * total else [None] * len(edges)


def _walks(surest: Sequence[int | None]) -> bool:
    if len(surest) < LEAST_BEATS or np.mean([note is not None for note in surest]) < LEAST_HELD:
        return False
    moves = [a != b for a, b in zip(surest, surest[1:]) if a is not None and b is not None]
    return bool(moves) and float(np.mean(moves)) >= LEAST_MOVING


class Reading(NamedTuple):
    """The chord on every beat, as a place in :data:`STATES`, the chance of each of them, and whether the bass walks."""

    path: list[int]
    chances: np.ndarray
    walks: bool


def read_chords(notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]], position: Sequence[int], meter: int) -> Reading:
    """The likeliest chords when the bass has the root where a chord begins.

    ``edges`` are the beats, and ``position`` says which beat of its bar each one is.
    """
    score, costs, walks = _evidence(notes, edges, position, meter)
    sure = {id(cost): _SURENESS * cost for cost in costs}
    return Reading(_best_path(score, costs), _chances(_SURENESS * score, [sure[id(cost)] for cost in costs]), walks)


def chords_fit(notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]], position: Sequence[int], meter: int) -> float | None:
    """How well the likeliest chords explain the song when its bars lie so, or ``None`` where the bass does not walk."""
    score, costs, walks = _evidence(notes, edges, position, meter)
    if not walks:
        return None
    total = score[0]
    for beat in range(1, len(score)):
        total = (total[:, None] - costs[beat]).max(axis=0) + score[beat]
    return float(total.max())


def _evidence(
    notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]], position: Sequence[int], meter: int
) -> tuple[np.ndarray, list[np.ndarray], bool]:
    """What every chord is worth on every beat, what each change costs there, and whether the bass walks."""
    low, surest = _bass_on_the_beats(notes, edges)
    heard = [note for note in notes if not note.echo]
    lengths = np.array([end - begin for begin, end in edges])[:, None]
    above = pitch_classes([note for note in heard if note.source in _ABOVE], edges) / lengths
    line = pitch_classes([note for note in heard if note.source in _LINE], edges) / lengths
    # Where a line plays with hardly any chords beside it, the line is all there is of the chords.
    above += (1.0 if above.sum() < _LITTLE_BESIDE * line.sum() else _TUNE) * line
    place = np.asarray(position)
    first, middle = place == 0, (place == meter // 2) & (meter % 2 == 0)
    score = np.zeros((len(edges), len(STATES)))
    for index, (root, kind) in enumerate(STATES):
        of_bass = np.full(12, _STRANGE)
        of_bass[list(KINDS[kind])] = _CHORD_TONE
        score[:, index] = above @ np.roll(_worth(kind), root) + low @ np.roll(of_bass, root)
        score[:, index] += low[:, root] * (first * _ROOT_FIRST + middle * _ROOT_MIDDLE)
        score[:, index] -= _A_SEVENTH * (len(KINDS[kind]) > 3)
    change = np.where(first, _CHANGE_FIRST, np.where(middle, _CHANGE_MIDDLE, _CHANGE_ELSEWHERE))
    walks = _walks(surest)
    # What each change costs, from every chord to every other.
    moves, others = _usual_moves() if walks else 0.0, 1 - np.eye(len(STATES))
    cost = {usual: np.maximum(usual - moves, _LEAST_CHANGE) * others for usual in (_CHANGE_FIRST, _CHANGE_MIDDLE, _CHANGE_ELSEWHERE)}
    if walks:
        # A walking bass plays the root of every chord. Am7 in a bar without any A is C with C in the bass.
        bars = np.cumsum(first)
        for bar in np.unique(bars):
            here = bars == bar
            absent = np.maximum(low[here].max(axis=0), above[here].max(axis=0)) < _ROOT_HEARD
            score[here] -= _ROOT_ABSENT * np.repeat(absent, len(KINDS))
    return score, [cost[usual] for usual in change], walks


@lru_cache(maxsize=1)
def _usual_moves() -> np.ndarray:
    """How much less it costs to go from one chord to another that jazz goes to most, a fifth below, as in Dm7, G7 and Cmaj7."""
    moves = np.zeros((len(STATES), len(STATES)))
    for index, (root, kind) in enumerate(STATES):
        for other, (next_root, next_kind) in enumerate(STATES):
            if (root - next_root) % 12 == 7:
                to_a_dominant = kind in ("m", "m7", "m7b5") and next_kind == "7"
                moves[index, other] = _TO_A_DOMINANT if to_a_dominant else _FROM_A_DOMINANT if kind == "7" else _A_FIFTH_DOWN
    return moves


def roots_are_missing(
    reading: Reading, triads: Sequence[Triad], notes: Sequence[HeardNote] = (), edges: Sequence[tuple[float, float]] = ()
) -> bool:
    """Whether ``triads`` name chords by their upper notes, a fifth above the root that the bass has in this reading.

    ``notes`` and ``edges``, the beats, show whether sevenths are played. Without them the two readings have to say it alone.
    """
    steps = [(step, triad.root) for triad in triads for step in range(triad.first, triad.after)]
    if not steps:
        return False
    named = [STATES[reading.path[step]] for step, _root in steps]
    apart = np.array([(root - other) % 12 for (_step, root), (other, _kind) in zip(steps, named)])
    agreed = np.mean(apart == 0)
    if not _AGREED_AT_ALL <= agreed <= 1 - _LEAST_DIFFERENT:
        return False
    above, sevenths = np.mean(apart[apart != 0] == 7), np.mean(["7" in kind for _root, kind in named])
    if above >= _OFTEN_ABOVE and sevenths >= _MANY_SEVENTHS and notes and _sevenths_played(triads, notes, edges) >= _SEVENTHS_PLAYED:
        return True
    if agreed < _LEAST_AGREED or sevenths < _ALL_SEVENTHS:
        return False
    sure = np.mean([reading.chances[step, reading.path[step]] for step, _root in steps])
    return bool(above >= _MOSTLY_ABOVE or above >= _A_FIFTH_ABOVE and sure >= _SURE)


def _sevenths_played(triads: Sequence[Triad], notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]]) -> float:
    """How long the accompaniment plays either seventh of these chords, against the note it plays longest in each."""
    above = pitch_classes([note for note in notes if note.source in _ABOVE and not note.echo], edges)
    shares, lengths = [], []
    for triad in triads:
        played = np.roll(above[triad.first : triad.after].sum(axis=0), -triad.root)
        shares.append(played[[10, 11]].max() / max(1e-6, played.max()))
        lengths.append(triad.after - triad.first)
    return float(np.average(shares, weights=lengths))


def sevenths_of(reading: Reading, triads: Sequence[Triad]) -> list[str] | None:
    """The seventh of every chord, or nothing for it, when this reading names the same roots and mostly sevenths."""
    steps = [(step, triad) for triad in triads for step in range(triad.first, triad.after)]
    if not steps:
        return None
    named = [STATES[reading.path[step]] for step, _triad in steps]
    if np.mean([root == triad.root for (root, _kind), (_step, triad) in zip(named, steps)]) < ROOTS_AGREE:
        return None
    if np.mean(["7" in kind for _root, kind in named]) < MOST_SEVENTHS:
        return None
    found = []
    for triad in triads:
        ways = {"": "m", "7": "m7"} if triad.minor else {"": "", "7": "7", "maj7": "maj7"}
        sure = np.log(reading.chances[triad.first : triad.after] + 1e-6).sum(axis=0)
        found.append(max(ways, key=lambda seventh: sure[STATES.index((triad.root, ways[seventh]))]))  # noqa: B023
    return found


def _best_path(score: np.ndarray, costs: Sequence[np.ndarray]) -> list[int]:
    total, back = score[0].copy(), []
    for beat in range(1, len(score)):
        reached = total[:, None] - costs[beat]
        back.append(reached.argmax(axis=0))
        total = reached.max(axis=0) + score[beat]
    path = [int(total.argmax())]
    for step in reversed(back):
        path.append(int(step[path[-1]]))
    return path[::-1]


def _chances(score: np.ndarray, costs: Sequence[np.ndarray]) -> np.ndarray:
    """How likely every chord is on every beat, by all beats before and after it."""
    before, after = np.zeros_like(score), np.zeros_like(score)
    before[0] = score[0]
    for beat in range(1, len(score)):
        before[beat] = np.log(np.exp(before[beat - 1] - before[beat - 1].max()) @ np.exp(-costs[beat])) + score[beat]
    for beat in range(len(score) - 2, -1, -1):
        level = after[beat + 1] + score[beat + 1]
        after[beat] = np.log(np.exp(-costs[beat + 1]) @ np.exp(level - level.max()))
    level = before + after
    level = np.exp(level - level.max(axis=1, keepdims=True))
    return level / level.sum(axis=1, keepdims=True)


__all__ = ["KINDS", "STATES", "MOST_SEVENTHS", "Reading", "WALKING_CHORDS_VERSION", "chords_fit", "read_chords", "roots_are_missing", "sevenths_of"]
