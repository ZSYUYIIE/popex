"""Where the bars of a song with a walking bass start, as its chords tell it.

Cymbals and a walking bass sound much alike on every beat, so drums say little about the bars of swing. The chords do: they
change on the first beat or in the middle of a bar, and there the bass has the root. So the chords are read four times, once for each
beat that may be the first, and the reading that explains the notes best tells where the bars start. See docs/beat-grid.md.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from app.chord_sevenths import HeardNote
from app.walking_chords import chords_fit

BEATS_PER_BAR = 4
#: The best reading has to be so much better than the others, and than the bars found before. In made-up songs 1.2 was wrong once.
LEAST_LEAD = 2.5
#: What a place costs where the bars found before do not go on evenly. Jazz seldom has a shorter bar, and a wrong one fits nearly as well.
_UNEVEN = 3.0
#: Makes of a lead how likely the bars are in place.
_SURENESS = 0.5


def bars_by_chords(notes: Sequence[HeardNote], pulses: Sequence[float], places: Sequence[int]) -> tuple[int, float] | None:
    """The first beat that starts a bar and how likely that is, or ``None`` where the chords do not tell.

    ``places`` says which beat of its bar every pulse is by the bars found before.
    """
    edges = list(zip(pulses, pulses[1:]))
    if not edges or (found := chords_fit(notes, edges, places[: len(edges)], BEATS_PER_BAR)) is None:
        return None
    ways = [[(beat - first) % BEATS_PER_BAR for beat in range(len(edges))] for first in range(BEATS_PER_BAR)]
    fits = [chords_fit(notes, edges, way, BEATS_PER_BAR) or 0.0 for way in ways]
    best = max(range(BEATS_PER_BAR), key=fits.__getitem__)
    rivals = [fit for first, fit in enumerate(fits) if first != best]
    if ways[best] != list(places[: len(edges)]):
        uneven = sum((after - before) % BEATS_PER_BAR != 1 for before, after in zip(places, places[1:]))
        rivals.append(found - _UNEVEN * uneven)
    if fits[best] - max(rivals) < LEAST_LEAD:
        return None
    return best, 1 / (1 + sum(math.exp(_SURENESS * (fit - fits[best])) for fit in rivals))


__all__ = ["LEAST_LEAD", "bars_by_chords"]
