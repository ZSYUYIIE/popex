"""Kicks and snares that nobody plays in swing.

A jazz drummer often plays the ride cymbal and the pedal hi-hat alone. Without separated stems the plucked bass then
sounds like a soft kick, and brushes or the piano like a snare, all through the song. Each of them is heard with little
confidence. Where the drummer does play a kick or a snare, at least some of its strokes are heard as good as surely, so a
drum of which no stroke is sure is left out of the score. The raw transcription keeps every stroke.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

#: The surest tenth of the strokes of a kick that is played has a confidence of 0.98 and more in 19 pieces of swing, and that of
#: one which is not played 0.93 at most in 36. For a snare it is 0.89 and more in 25, and below 0.87 in 23 of 30 without one.
_SURE_KICK, _SURE_BODY = 0.95, 0.87
_SUREST_TENTH = 90
_DRUMS = (("bass drum", ("kick",), _SURE_KICK), ("snare and tom", ("snare", "tom"), _SURE_BODY))


def without_unplayed(hits: Sequence[Mapping[str, Any]]) -> tuple[list[Mapping[str, Any]], dict[str, int]]:
    """The ``hits`` of a swinging song without the drums that nobody seems to play, and how many were left out of each."""
    kept, left_out = list(hits), {}
    for name, kinds, sure in _DRUMS:
        mine = [hit for hit in kept if hit["rawKind"] in kinds and hit["sourceKind"] == "full_mix"]
        if mine and np.percentile([float(hit["confidence"]) for hit in mine], _SUREST_TENTH) < sure:
            left_out[name] = len(mine)
            ids = {id(hit) for hit in mine}
            kept = [hit for hit in kept if id(hit) not in ids]
    return kept, left_out


__all__ = ["without_unplayed"]
