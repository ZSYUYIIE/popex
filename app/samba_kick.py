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
#: A quarter of a beat beside them it takes more, and so many beats of dance music that was followed rightly have one.
_BESIDE, _EVERY = 0.8, 0.85
_FEWEST_CLAPS = 12
#: Ten metal songs whose beats came from the drum hits have 73% of the snares and more on them, and 32 to 74% of the kicks halfway
#: between. In dance music these are 96% and more.
#: With a steady tempo, a metal song has 31% there and a dance piece 70%.
_SNARE_NEAR, _SNARE_THERE, _ONLY_KICK, _MOSTLY_KICK = 0.15, 0.6, 0.85, 0.5
#: A kick that plays once in nearly every beat and hardly elsewhere, with the beats of the tracker up to this far beside it.
_ONCE, _AT_ONE_PLACE, _WANDERS = 0.8, 0.85, 0.2
#: In dance music without claps the kick is heard a little more often than the bass on the other side of the beat. Metal can
#: have such kicks too, but there the snare is on four in ten beats and more.
_MORE_OFTEN, _FEW_SNARES = 0.03, 0.28
#: Where the kick is hardly ever on a pulse, half of the places between them are enough.
_HARDLY_ON, _HALF_BETWEEN = 0.15, 0.5
#: The beat of a steady kick is this long, in seconds; each kick lies this near its line, in beats; and so many places have one.
_SHORTEST_BEAT, _LONGEST_BEAT, _ON_THE_LINE, _FILLED = 0.31, 0.72, 0.08, 0.75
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


def kick_beside(kicks: Sequence[float], pulses: int, snares: Sequence[float] = ()) -> float | None:
    """How far after the pulses the kick is when it plays there nearly always and seldom on one. No music counts its beats so.

    A bass between the beats can sound like a kick as well. Then the kick is on both sides, and the claps say which is the
    beat, or without them the side that has more.
    """
    if pulses < _FEWEST_BEATS:
        return None
    share = lambda place: np.mean(_played_at(kicks, pulses, place))  # noqa: E731
    claps = np.asarray(snares, dtype=float)
    if len(claps) >= _FEWEST_CLAPS and share(0.5) >= _EVERY and np.mean(np.abs(claps % 1 - 0.5) <= _NEAR / 4) >= _EVERY:
        return 0.5
    if share(0.5) >= max(_EVERY, share(0) + _MORE_OFTEN) and np.mean(_played_at(claps, pulses, 0)) <= _FEW_SNARES:
        return 0.5
    alone = lone_kick(kicks, pulses)
    if alone is not None and round(4 * alone) % 4:
        return round(4 * alone) / 4
    if share(0) > _ON:
        return None
    if share(0.5) >= (_HALF_BETWEEN if share(0) <= _HARDLY_ON else _BETWEEN):
        return 0.5
    found = max((0.25, 0.75), key=share)
    return found if share(found) >= _BESIDE else None


def snare_outweighs(snares: Sequence[float], kicks: Sequence[float], beside: float, *, steady: bool = False) -> bool:
    """Whether beats that the drum hits gave stay where the snare is, though the kick plays more often ``beside`` them.

    So it is in metal whose kicks gallop. A kick that plays hardly anywhere else is the beat of dance music, with claps beside it.
    Beats put on a ``steady`` tempo are nearer to the tracked ones, which dance music often has beside its kick.
    """
    snare, kick = np.asarray(snares, dtype=float), np.asarray(kicks, dtype=float)
    there = lambda places, at: float(np.mean(np.abs(places - at - np.round(places - at)) <= _SNARE_NEAR))  # noqa: E731
    return len(snare) >= _FEWEST_CLAPS and len(kick) > 0 and there(snare, 0.0) >= _SNARE_THERE and there(kick, beside) <= (_MOSTLY_KICK if steady else _ONLY_KICK)


def lone_kick(kicks: Sequence[float], pulses: int) -> float | None:
    """How far after the pulses the kick is when it plays there once in nearly every beat and hardly anywhere else.

    That is the beat of dance music, also where the tracker wanders a little. ``None`` for any other kick.
    """
    places = np.asarray(kicks, dtype=float)
    if pulses < _FEWEST_BEATS or not len(places):
        return None
    usual = float(np.angle(np.exp(2j * np.pi * places).mean()) / (2 * np.pi))
    aside = (places - usual + 0.5) % 1 - 0.5
    usual += float(np.median(aside))
    there = np.abs((places - usual + 0.5) % 1 - 0.5) <= _WANDERS
    beats = np.unique(np.round(places[there] - usual))
    return usual % 1 if there.mean() >= _AT_ONE_PLACE and len(beats) >= _ONCE * (pulses - 1) else None


def steady_kick(kicks: Sequence[float]) -> tuple[float, float] | None:
    """The beat in seconds, and when it first falls, of a kick that plays as evenly as a machine; ``None`` for any other.

    ``kicks`` are seconds. Nearly every kick lies on one even line, and nearly every place of the line has a kick.
    """
    times = np.sort(np.asarray(kicks, dtype=float))
    steps = np.diff(times)
    usual = steps[(steps >= _SHORTEST_BEAT) & (steps <= _LONGEST_BEAT)]
    if len(times) < _FEWEST_BEATS or not len(usual):
        return None
    counted = np.concatenate([[0], np.cumsum(np.round(steps / np.median(usual)))])
    there = np.ones(len(times), dtype=bool)
    for _round in range(3):
        if len(np.unique(counted[there])) < _FEWEST_BEATS:
            return None
        beat, first = np.polyfit(counted[there], times[there], 1)
        places = (times - first) / max(beat, _SHORTEST_BEAT / 2)
        counted = np.round(places)
        there = np.abs(places - counted) <= _ON_THE_LINE
    filled = len(np.unique(counted[there])) / (counted[-1] - counted[0] + 1)
    if not _SHORTEST_BEAT <= beat <= _LONGEST_BEAT or there.mean() < _AT_ONE_PLACE or filled < _FILLED:
        return None
    return float(beat), float(first + beat * counted[there][0])


def kick_on_every_beat(kicks: Sequence[float], pulses: int) -> bool:
    """Whether nearly every pulse has a kick, as in dance music followed on its beat."""
    return pulses >= _FEWEST_BEATS and bool(np.mean(_played_at(kicks, pulses, 0)) >= _EVERY)


def _played_at(kicks: Sequence[float], pulses: int, place: float) -> np.ndarray:
    """Whether a kick plays ``place`` after each pulse, without the first one."""
    places = np.sort(np.asarray(kicks, dtype=float))
    wanted = np.arange(1, pulses) + place
    near = np.searchsorted(places, wanted + _NEAR / 4, "right") - np.searchsorted(places, wanted - _NEAR / 4, "left")
    return near > 0


__all__ = ["SLOWEST_SAMBA_BPM", "beat_of_the_kick", "kick_beside", "kick_on_every_beat", "lone_kick", "snare_outweighs", "steady_kick"]
