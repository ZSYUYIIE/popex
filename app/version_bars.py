"""Which bars of two versions of a song belong together.

A live version may have a longer intro, a verse less or other chords in the bridge. Every bar is described by what
sounds in it: the pitches of the melody, of the bass and of everything together, without octaves. A path through both
scores then takes like bars together and leaves out what only one version has. Nothing is moved between the versions:
each keeps its own score, and this only says where to look.

See docs/song-library.md for how often the bars found are the right ones.
"""

from __future__ import annotations

import statistics
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.score_construction import parse_chord_symbol
from app.version_keys import sounding

VERSION_BARS_VERSION = "version-bars-v2"

#: How much the melody, the bass and all notes together count in the likeness of two bars.
_WEIGHTS = (0.3, 0.2, 0.5)
#: Two bars are more alike than not from this likeness on.
_ALIKE = 0.6
#: What it costs to leave out bars of one version, however many.
_LEAVING = 1.0
#: Fewer bars in a row than this prove nothing.
MIN_RUN = 4
#: Runs at the same place of both versions are one, when no more bars than this between them sound different.
_BRIDGED = 4
#: With fewer bars together than this share of the shorter version, the two were not lined up.
_LEAST_SHARE = 0.3
#: A draft that counts twice as fast has bars half as long. Two of them as one are more alike to those of any song, so
#: more of the song has to match then, and better: every bar has to be this much more alike than is needed on average.
#: Pairs of one song reach 0.07 and more, those of different songs 0.03 at most.
_TWICE, _LEAST_SHARE_JOINED, _LEAST_GAIN_JOINED = (1.7, 2.4), 0.6, 0.05
#: Two scores are of one song when every bar is this much more alike on average than is needed. Fewer bars say nothing.
_SAME_SONG, _LEAST_BARS_OF_A_SONG = 0.03, 8
_NOTHING = float("-inf")
#: So many pairs of bars are compared at most, which takes about a second.
_MOST_PAIRS = 400_000


@dataclass(frozen=True)
class Run:
    """Bars of both versions that follow each other in both; indices from 0."""

    first: int
    second: int
    bars: int


@dataclass(frozen=True)
class Beside:
    """The parts of two versions side by side, and which draft counts twice as fast: ``first``, ``second`` or neither."""

    parts: list[dict[str, Any]]
    twice_as_fast: str | None


def bar_signs(document: Mapping[str, Any]) -> np.ndarray:
    """What sounds in each bar: three rows of twelve pitch classes, each of length one, or zero where nothing does."""
    measures = document["measures"]
    signs = np.zeros((len(measures), 3, 12))
    for index, measure in enumerate(measures):
        for note in measure["notes"]:
            midi, kind = note["midiNote"], note["sourceKind"]
            long = max(0.1, float(note.get("quantizedDurationBeats") or 0.25)) ** 0.5
            signs[index, 2, midi % 12] += long
            if kind in ("mix_melody", "vocals"):
                signs[index, 0, midi % 12] += long
            elif kind in ("mix_bass", "bass"):
                signs[index, 1, midi % 12] += long
    return _of_length_one(signs)


def _of_length_one(signs: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(signs, axis=2, keepdims=True)
    return np.divide(signs, norms, out=np.zeros_like(signs), where=norms > 0)


def likeness(first: np.ndarray, second: np.ndarray, semitones: int = 0) -> np.ndarray:
    """How alike every bar of the one is to every bar of the other, from 0 to 1, the second moved by ``semitones``."""
    moved = np.roll(second, semitones, axis=2)
    total, weight = np.zeros((len(first), len(second))), np.zeros((len(first), len(second)))
    for row, share in enumerate(_WEIGHTS):
        a, b = first[:, row], moved[:, row]
        there, too = a.any(axis=1), b.any(axis=1)
        either = share * (there[:, None] | too[None, :])  # silence in both says nothing, in one it is a difference
        total += share * (a @ b.T)
        weight += either
    return np.divide(total, weight, out=np.full_like(total, _ALIKE), where=weight > 0)


def path(alike: np.ndarray) -> tuple[list[Run], float]:
    """The likeliest way through both versions, as runs of bars that go together, and how good it is.

    Leaving out bars costs the same at the ends as in the middle. Were it free there, a song that lacks its second
    verse would rather lack everything before the third.
    """
    rows, columns = alike.shape
    gain = (alike - _ALIKE).tolist()
    # Best score of a way that ends with a pair (0), or with a bar left out of the second (1) or the first version (2).
    before = np.zeros((3, rows + 1, columns + 1), np.int8)
    none = float("-inf")
    pair, over, under = [0.0] + [none] * columns, [none] * (columns + 1), [none] * (columns + 1)
    for j in range(1, columns + 1):
        under[j], before[2, 0, j] = -_LEAVING, 0 if j == 1 else 2
    for i in range(1, rows + 1):
        above, pair, over, under = (pair, over, under), [none] * (columns + 1), [none] * (columns + 1), [none] * (columns + 1)
        for j in range(columns + 1):
            if j:
                ways = [state[j - 1] for state in above]
                best = ways.index(max(ways))
                pair[j], before[0, i, j] = ways[best] + gain[i - 1][j - 1], best
                ways = [pair[j - 1] - _LEAVING, over[j - 1] - _LEAVING, under[j - 1]]
                best = ways.index(max(ways))
                under[j], before[2, i, j] = ways[best], best
            opened, going = above[0][j] - _LEAVING, above[1][j]
            over[j], before[1, i, j] = max(opened, going), int(going >= opened)
    i, j, last = rows, columns, [pair[columns], over[columns], under[columns]]
    good = max(last)
    state, pairs = last.index(good), []
    while i > 0 or j > 0:
        came = int(before[state, i, j])
        if state == 0:
            pairs.append((i - 1, j - 1))
        i, j, state = i - (state != 2), j - (state != 1), came
    return _runs(pairs[::-1]), good


def _goodness(alike: np.ndarray) -> np.ndarray:
    """How good the likeliest ways of :func:`path` are for several likenesses of the same size at once."""
    several, rows, columns = alike.shape
    gain = alike - _ALIKE
    nothing = np.full((several, 1), _NOTHING)
    pair = np.hstack([np.zeros((several, 1)), np.full((several, columns), _NOTHING)])
    over = np.full_like(pair, _NOTHING)
    under = np.hstack([nothing, np.full((several, columns), -_LEAVING)])
    for row in range(rows):
        best = np.maximum(np.maximum(pair, over), under)
        over = np.maximum(over, pair - _LEAVING)
        pair = np.hstack([nothing, best[:, :-1] + gain[:, row]])
        under = np.hstack([nothing, np.maximum.accumulate(np.maximum(pair, over)[:, :-1] - _LEAVING, axis=1)])
    return np.maximum(np.maximum(pair, over), under)[:, -1]


def _matched(first: np.ndarray, second: np.ndarray, semitones: int, least: float) -> tuple[list[Run], float]:
    """The bars that go together by their signs, and how well; none when they are less than a share of the shorter version."""
    counts = len(first), len(second)
    if not all(counts) or counts[0] * counts[1] > _MOST_PAIRS:
        return [], _NOTHING
    runs, good = path(likeness(first, second, -semitones))
    runs = _bridged(runs)
    enough = sum(run.bars for run in runs) >= max(MIN_RUN, least * min(counts))
    return (runs, good) if enough else ([], _NOTHING)


@dataclass(frozen=True)
class Heard:
    """What the bars of a score sound like, and how long they are: enough to know the song again."""

    signs: np.ndarray
    bar_seconds: float


def heard(document: Mapping[str, Any]) -> Heard:
    lengths = [bar["endSeconds"] - bar["startSeconds"] for bar in document["measures"]]
    return Heard(bar_signs(document), statistics.median(lengths) if lengths else 0.0)


def same_song(first: Heard, second: Heard) -> tuple[float, int] | None:
    """How surely two scores are of one song, whatever their keys, and how many semitones the second is higher.

    The first number is how much more alike a bar is on average than is needed; ``None`` when that is too little to say.
    """
    best: tuple[float, int] | None = None
    for (one, other), _groups in _ways(first, second):
        shorter = min(len(one), len(other))
        if shorter < _LEAST_BARS_OF_A_SONG or len(one) * len(other) > _MOST_PAIRS:
            continue
        good = _goodness(np.stack([likeness(one, other, -step) for step in range(12)])) / shorter
        step = int(good.argmax())
        if good[step] >= _SAME_SONG and (best is None or good[step] > best[0]):
            best = float(good[step]), (step + 5) % 12 - 5
    return best


def _ways(first: Heard, second: Heard) -> Iterator[tuple[tuple[np.ndarray, np.ndarray], list[list[list[int]]]]]:
    """The bars of both as they are, then with two of the draft that counts twice as fast as one, from either on."""
    sides = [[[index] for index in range(len(side.signs))] for side in (first, second)]
    yield (first.signs, second.signs), sides
    faster = _faster(first.bar_seconds, second.bar_seconds)
    if faster is None:
        return
    signs, count = (first, second)[faster].signs, len(sides[faster])
    for start in (0, 1):
        pairs = [list(range(max(0, at), min(at + 2, count))) for at in range(-start, count, 2)]
        joined = [first.signs, second.signs]
        joined[faster] = _of_length_one(np.stack([signs[pair].sum(axis=0) for pair in pairs]))
        yield (joined[0], joined[1]), [pairs if side == faster else bars for side, bars in enumerate(sides)]


def compare_bars(first: Mapping[str, Any], second: Mapping[str, Any], semitones: int | None = None) -> Beside | None:
    """What becomes of the bars of the first version in the second, in order, or ``None`` when they do not match.

    Every part has the bars of either version, counted from 1, or ``None`` where that version has none that sound.
    Parts that are ``together`` say where the chords differ: the first of them may be a real difference, or a mistake
    in one draft. The second is so many ``semitones`` higher; when that is not known, the keys are set beside each other
    in which the two are surely one song. Where one draft has bars half as long, because it counts the song twice as fast, two of them are
    taken as one.
    """
    sounds = heard(first), heard(second)
    if semitones is None:
        semitones = (same_song(*sounds) or (0.0, 0))[1]
    best, runs, good, faster = [], [], _NOTHING, None
    for number, (signs, groups) in enumerate(_ways(*sounds)):
        found, as_good = _matched(*signs, semitones, _LEAST_SHARE_JOINED if number else _LEAST_SHARE)
        if as_good > max(good, _LEAST_GAIN_JOINED * min(map(len, signs)) if number else _NOTHING):
            best, runs, good = groups, found, as_good
            faster = _faster(*(side.bar_seconds for side in sounds)) if number else None
    if not runs:
        return None
    parts: list[dict[str, Any]] = []
    at = [0, 0]
    for run in [*runs, Run(len(best[0]), len(best[1]), 0)]:
        here, there = (
            _bars(groups[start:until]) if _sounds(document, groups[start:until]) else None
            for document, groups, start, until in zip((first, second), best, at, (run.first, run.second))
        )
        if here or there:
            parts.append({"together": False, "bars": here, "otherBars": there, "otherChords": []})
        if run.bars:
            at = [run.first + run.bars, run.second + run.bars]
            both = [groups[start:until] for groups, start, until in zip(best, (run.first, run.second), at)]
            parts.append({
                "together": True, "bars": _bars(both[0]), "otherBars": _bars(both[1]),
                "otherChords": _other_chords(first, second, list(zip(*both)), semitones),
            })
    return Beside(parts, None if faster is None else ("first", "second")[faster])


def _faster(*bar_seconds: float) -> int | None:
    """Which of the two has bars about half as long as the other, 0 or 1."""
    if min(bar_seconds) <= 0 or not _TWICE[0] <= max(bar_seconds) / min(bar_seconds) <= _TWICE[1]:
        return None
    return bar_seconds.index(min(bar_seconds))


def _bars(groups: Sequence[Sequence[int]]) -> list[int] | None:
    return [groups[0][0] + 1, groups[-1][-1] + 1] if groups else None


def _sounds(document: Mapping[str, Any], groups: Sequence[Sequence[int]]) -> bool:
    bars = [document["measures"][at] for group in groups for at in group]
    return any(bar["notes"] or bar.get("percussionHits") or _chords([bar]) for bar in bars)


def _other_chords(
    first: Mapping[str, Any], second: Mapping[str, Any], pairs: Sequence[tuple[Sequence[int], Sequence[int]]], semitones: int
) -> list[dict[str, Any]]:
    """The bars in which both versions have chords and not one in common, major and minor told apart."""
    found = []
    for here, there in pairs:
        names = [_chords([document["measures"][at] for at in bars]) for document, bars in ((first, here), (second, there))]
        plain = [{_triad(name, moved) for name in bar} for bar, moved in zip(names, (semitones, 0))]
        if all(plain) and not plain[0] & plain[1]:
            found.append({"bar": here[0] + 1, "otherBar": there[0] + 1, "chords": names[0], "otherChords": names[1]})
    return found


def _chords(measures: Sequence[Mapping[str, Any]]) -> list[str]:
    names: list[Any] = []
    for measure in measures:
        whole = measure.get("chordSymbol")
        names += [whole] if whole else [change.get("symbol") for change in measure.get("chordChanges") or ()]
    return [name for name in dict.fromkeys(names) if isinstance(name, str) and parse_chord_symbol(name) is not None]


def _triad(name: str, semitones: int) -> tuple[Any, bool]:
    root, kind, _bass = sounding(name, semitones)
    return root, kind.startswith(("minor", "major-minor", "diminished", "half-diminished"))


def _bridged(runs: Sequence[Run]) -> list[Run]:
    whole: list[Run] = []
    for run in runs:
        last = whole[-1] if whole else None
        if last and run.first - run.second == last.first - last.second and run.first - last.first - last.bars <= _BRIDGED:
            whole[-1] = Run(last.first, last.second, run.first + run.bars - last.first)
        else:
            whole.append(run)
    return whole


def _runs(pairs: Sequence[tuple[int, int]]) -> list[Run]:
    runs: list[Run] = []
    for first, second in pairs:
        last = runs[-1] if runs else None
        if last and (first, second) == (last.first + last.bars, last.second + last.bars):
            runs[-1] = Run(last.first, last.second, last.bars + 1)
        else:
            runs.append(Run(first, second, 1))
    return [run for run in runs if run.bars >= MIN_RUN]


__all__ = ["MIN_RUN", "Beside", "Heard", "Run", "VERSION_BARS_VERSION", "bar_signs", "compare_bars", "heard", "likeness", "path", "same_song"]
