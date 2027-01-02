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
#: So much better bars of three or four have to fit. In made-up waltzes that swing three lead by 6 and more, in 5/4 and 7/4 either by less than 5.
LEAST_METER_LEAD = 5.0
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


def three_or_four(notes: Sequence[HeardNote], pulses: Sequence[float]) -> tuple[int, float] | None:
    """Whether a bar has three beats or four and how likely that is, or ``None`` where the chords do not clearly tell."""
    edges = list(zip(pulses, pulses[1:]))
    fits = {}
    for meter in (3, 4):
        ways = [chords_fit(notes, edges, [(beat - first) % meter for beat in range(len(edges))], meter) if edges else None for first in range(meter)]
        if ways[0] is None:
            return None
        fits[meter] = max(ways)
    lead = fits[3] - fits[4]
    return None if abs(lead) < LEAST_METER_LEAD else (3 if lead > 0 else 4, 1 / (1 + math.exp(-_SURENESS * abs(lead))))


__all__ = ["LEAST_LEAD", "LEAST_METER_LEAD", "bars_by_chords", "three_or_four"]
