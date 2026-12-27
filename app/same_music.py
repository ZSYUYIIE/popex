"""Where else in a score a mistake was made that the musician just corrected.

A chorus that comes three times is heard three times, and nearly always with the same mistakes. So when the chords of a
bar are corrected, this finds the bars that sound the same, stand among bars that sound the same, and showed the same
chords. They are only offered: the musician says which of them are changed. In whole pop songs the correction was right
in four of five such bars; see docs/same-music.md.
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


__all__ = ["MOST_OFFERED", "SAME_MUSIC_VERSION", "bars_with_the_same_chords"]
