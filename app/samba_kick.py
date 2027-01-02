"""The kick of a samba, a bossa nova or dance music, which says where the beat is.

It plays on the beat and a sixteenth before it, all the time; in a bossa nova, counted twice as fast, on every other beat
and an eighth before it. To a beat tracker both kicks are alike, and so is a beat between them. But of two kicks that
close the later one is the beat, and such a song is no slow song. Dance music has its kick on every beat, and a tracker may
follow the open hi-hat between them. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

#: So many of the beats have both kicks, and so many of the kicks are there.
_BOTH, _THERE = 0.6, 0.85
#: How near its place a kick is, in sixteenths.
_NEAR = 0.4
_FEWEST_BEATS = 16
#: So many of the places between the pulses have a kick in dance music followed beside its beat, and so many
#: pulses at most. In metal a cymbal on the beat hides many kicks there, but not that many.
_BETWEEN, _ON = 0.6, 0.35
#: A samba is hardly slower than 85 when its kick is on every beat, and a bossa nova hardly faster than 160 with it on every
#: other one. So what seems to be a slower samba is a bossa nova followed at half its speed.
SLOWEST_SAMBA_BPM = 82.0


def beat_of_the_kick(kicks: Sequence[float], pulses: int) -> tuple[float, int] | None:
    """How far after the first pulse the kick has its beat, and after how many pulses it is there again; ``None`` for other kicks.

    ``kicks`` are places counted in ``pulses``. The beat comes back after one pulse, as in a samba, or after two, as in a
    bossa nova.
    """
    places = np.asarray(kicks, dtype=float)
    if pulses < _FEWEST_BEATS or not len(places):
        return None
    for period in (1, 2):
        sixteenths = places * 4 / period
        counted = np.round(sixteenths)
        counted = np.where(np.abs(sixteenths - counted) <= _NEAR, counted, np.nan)
        played = set(counted[~np.isnan(counted)].tolist())
        for beat in range(4):
            both = [4 * number + beat in played and 4 * number + beat - 1 in played for number in range(1, pulses // period)]
            if np.mean(both) >= _BOTH and np.mean(np.isin(counted % 4, (beat, (beat - 1) % 4))) >= _THERE:
                return beat * period / 4, period
    return None


def kick_between(kicks: Sequence[float], pulses: int) -> bool:
    """Whether the kick plays between nearly all pulses and seldom on one. No music counts its beats so."""
    if pulses < _FEWEST_BEATS:
        return False
    halves = np.asarray(kicks, dtype=float) * 2
    played = set(np.round(halves)[np.abs(halves - np.round(halves)) <= _NEAR / 2].tolist())
    between, on = (np.mean([2 * pulse + half in played for pulse in range(1, pulses)]) for half in (1, 0))
    return bool(between >= _BETWEEN and on <= _ON)


__all__ = ["SLOWEST_SAMBA_BPM", "beat_of_the_kick", "kick_between"]
