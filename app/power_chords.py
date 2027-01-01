"""Chords of a root and a fifth alone, as distorted guitars play them in rock and metal: C5.

:mod:`app.audio_chords` compares every beat with triads, so such a chord always came out as major or minor, whichever
the scale or an overtone suggested. The transcribed notes say better whether a third is played. One chord is too little
to tell: a third may not have been heard, or the tune may sing it. So all chords on a root are judged together, and only
a song that has such chords on two roots or more is taken to be one that uses them. Overtones of a distorted guitar
sound like a major third, so the sound itself is not asked. See docs/audio-chords.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from app.chord_sevenths import HeardNote, Triad, pitch_classes

#: The thirds may sound for at most this share of the time of the roots and fifths, ...
MOST_THIRD = 0.10
#: ... the fifth has to sound for this share of the chords, as sure as its notes are, ...
LEAST_FIFTH = 0.15
#: ... and the chords on a root have to come so often, and last so long together.
LEAST_CHORDS, LEAST_SECONDS = 3, 4.0
#: On so many roots a song has to have them.
LEAST_ROOTS = 2
#: A verse may have them and the chorus full chords on the same roots, whose thirds are hard to hear through distortion.
#: So at least half of this many chords before and after one have to be without a third too.
AROUND = 3
_ACCOMPANIMENT_AND_TUNE = frozenset({"other", "mix_chords", "vocals", "mix_melody", "full_mix"})


def power_chords(triads: Sequence[Triad], notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]]) -> set[int]:
    """The first step of every chord that is a root and a fifth alone."""
    heard = pitch_classes([note for note in notes if note.source in _ACCOMPANIMENT_AND_TUNE and not note.echo], edges)
    found: list[list[Triad]] = []
    for root in {triad.root for triad in triads}:
        same = [triad for triad in triads if triad.root == root]
        seconds = sum(edges[triad.after - 1][1] - edges[triad.first][0] for triad in same)
        level = np.roll(sum(heard[triad.first : triad.after].sum(axis=0) for triad in same), -root)
        if (
            len(same) >= LEAST_CHORDS
            and seconds >= LEAST_SECONDS
            and level[7] >= LEAST_FIFTH * seconds
            and level[3] + level[4] <= MOST_THIRD * (level[0] + level[7])
        ):
            found.append(same)
    if len(found) < LEAST_ROOTS:
        return set()
    bare = {triad.first for same in found for triad in same}

    def among_others(index: int) -> bool:
        around = [triads[i].first in bare for i in range(max(0, index - AROUND), min(len(triads), index + AROUND + 1)) if i != index]
        return 2 * sum(around) >= len(around)

    return {triad.first for index, triad in enumerate(triads) if triad.first in bare and among_others(index)}


__all__ = ["LEAST_ROOTS", "power_chords"]
