"""Where else in a score a mistake was made that the musician just corrected.

A chorus that comes three times is heard three times, and nearly always with the same mistakes. So when the chords of a
bar are corrected, this finds the bars that sound the same, stand among bars that sound the same, and showed the same
chords. They are only offered: the musician says which of them are changed. In whole pop songs the correction was right
in four of five such bars; see docs/same-music.md. The same holds for notes: where a doubtful
one is right or wrong, nine in ten of its doubtful repeats are so too.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

import numpy as np

from app.score_corrections import chord_text
from app.short_bars import measure_beats
from app.version_bars import bar_signs, likeness

SAME_MUSIC_VERSION = "same-music-v1"
#: So many bars in a row are compared, the bar in question anywhere among them.
_PASSAGE = 4
#: Bars and passages at least this alike, from 0 to 1, are the same music.
_ALIKE = 0.8
#: So many bars are offered at most, the most alike first.
MOST_OFFERED = 100
#: So many repeats of a bar are named at most, the most alike first.
MOST_REPEATS = 32


def bars_with_the_same_chords(document: Mapping[str, Any], bar: int, *, but: Collection[int] = ()) -> list[int]:
    """The other bars with the same music as ``bar`` and the same chords written, in the order they are played.

    ``document`` is the score as it was before the correction, and ``but`` are bars the musician has already seen to.
    """
    measures = document["measures"]
    meter = document["timing"]["beatsPerMeasure"]
    written, beats = chord_text(measures[bar]), measure_beats(measures[bar], meter)
    same = [
        index
        for index, measure in enumerate(measures)
        if index != bar and index not in but and chord_text(measure) == written and measure_beats(measure, meter) == beats
    ]
    if not same or not measures[bar]["notes"]:
        return []
    signs = bar_signs(document)
    here = _around(signs, bar)
    found = []
    for index in same:
        alone = float(likeness(signs[bar : bar + 1], signs[index : index + 1])[0, 0])
        if alone >= _ALIKE and (passage := _passage_likeness(here, _around(signs, index))) >= _ALIKE:
            found.append((-passage, -alone, index))
    return sorted(index for _passage, _alone, index in sorted(found)[:MOST_OFFERED])


def repeats(document: Mapping[str, Any]) -> list[list[int]]:
    """For every bar the others with the same music, in the order they are played."""
    measures, meter = document["measures"], document["timing"]["beatsPerMeasure"]
    count = len(measures)
    if count < _PASSAGE:
        return [[] for _measure in measures]
    signs = bar_signs(document)
    alone = likeness(signs, signs)
    # The likeness of the passages that start with each two bars, then the best of the passages that hold the two.
    starts = sum(alone[step : count - _PASSAGE + 1 + step, step : count - _PASSAGE + 1 + step] for step in range(_PASSAGE)) / _PASSAGE
    passages = np.zeros_like(alone)
    for step in range(_PASSAGE):
        inside = passages[step : step + len(starts), step : step + len(starts)]
        np.maximum(inside, starts, out=inside)
    beats = np.array([measure_beats(measure, meter) for measure in measures])
    sounds = np.array([bool(measure["notes"]) for measure in measures])
    same = (alone >= _ALIKE) & (passages >= _ALIKE) & (beats[:, None] == beats[None, :]) & sounds[:, None] & sounds[None, :]
    np.fill_diagonal(same, False)
    found = []
    for bar in range(count):
        others = np.flatnonzero(same[bar])
        best = np.lexsort((others, -alone[bar, others], -passages[bar, others]))[:MOST_REPEATS]
        found.append(sorted(others[best].tolist()))
    return found


def _around(signs: np.ndarray, bar: int) -> list[np.ndarray | None]:
    """The bars a passage with ``bar`` in it can hold; ``None`` before the start and after the end."""
    return [signs[index] if 0 <= index < len(signs) else None for index in range(bar - _PASSAGE + 1, bar + _PASSAGE)]


def _passage_likeness(first: list[np.ndarray | None], second: list[np.ndarray | None]) -> float:
    """How alike the most similar passage of both is, over all passages that hold both bars at the same place."""
    alike = [
        float(likeness(a[None], b[None])[0, 0]) if a is not None and b is not None else None
        for a, b in zip(first, second)
    ]
    passages = [alike[start : start + _PASSAGE] for start in range(_PASSAGE)]
    return max((sum(passage) / _PASSAGE for passage in passages if None not in passage), default=0.0)


__all__ = ["MOST_OFFERED", "MOST_REPEATS", "SAME_MUSIC_VERSION", "bars_with_the_same_chords", "repeats"]
