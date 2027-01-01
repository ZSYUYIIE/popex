"""Stretches of a full mix in which no bass plays yet, or none any more.

The bass of a mix is the likeliest line of low notes, so where the bass player rests, the lowest notes of a piano or guitar
are taken for it. They lie higher than the bass does elsewhere. Where the drums are silent as well, as before a band enters,
such notes go back to the accompaniment. See docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

#: Drums that are silent for so long may have a band that is silent with them.
REST_SECONDS = 6.0
#: There nearly all low notes lie this far above the middle of the bass elsewhere. A bass that plays without the drums
#: does not: 241 drafts whose bass plays throughout, 115 of them with drums that rest, lose no note.
_HIGHER, _LOW_SHARE = 5, 10
#: With fewer notes elsewhere, or fewer drum hits, too little is known of the band.
_LEAST_NOTES, _LEAST_HITS = 16, 32


def not_the_bass(bass: Sequence[tuple[float, int]], hits: Sequence[float]) -> list[bool]:
    """Which notes of the bass line, given as ``(start, midi)``, are played while the bass rests."""
    rests = np.zeros(len(bass), bool)
    if len(hits) < _LEAST_HITS or len(bass) <= _LEAST_NOTES:
        return rests.tolist()
    starts, pitches = np.array([start for start, _midi in bass]), np.array([midi for _start, midi in bass])
    edges = [0.0, *sorted(hits), np.inf]
    # A note struck with the first hit after the silence belongs to what follows.
    silences = [
        (starts >= since - 0.1) & (starts < until - 0.1)
        for since, until in zip(edges, edges[1:])
        if until - since >= REST_SECONDS
    ]
    elsewhere = pitches[~np.any(silences, axis=0)] if silences else pitches
    if len(elsewhere) < _LEAST_NOTES:
        return rests.tolist()
    for silence in silences:
        if silence.any() and np.percentile(pitches[silence], _LOW_SHARE) >= np.median(elsewhere) + _HIGHER:
            rests |= silence
    return rests.tolist()


__all__ = ["REST_SECONDS", "not_the_bass"]
