"""Single bars that are shorter than the rest, such as one bar of 2/4 in a song in 4/4.

Songs often put half a bar before a chorus. A score keeps one time signature
and one simple rule for positions, "bar ``n`` starts at beat ``n * meter``",
so a short bar takes the same room as the others and its last beats are simply
not there: no note starts in them, they last no time, and they are never
counted in a length. Only the short bar itself says so, in its ``beats`` field.

Everything that turns positions into lengths, times or written notes goes
through this module, so the missing beats are taken out in one place.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

# The field of a measure that is shorter than the time signature says.
SHORT_BAR_KEY = "beats"
# A written position this close to a beat is on it.
_NEAR = 1e-6


def measure_beats(measure: Mapping[str, Any], meter: int) -> int:
    """How many beats one measure really has."""
    beats = measure.get(SHORT_BAR_KEY)
    if beats is None:
        return meter
    if type(beats) is not int or not 1 <= beats < meter:
        raise ValueError("A short bar must have fewer beats than the time signature, and at least one.")
    return beats


def short_bars(measures: Sequence[Mapping[str, Any]], meter: int) -> dict[int, int]:
    """The bars that are shorter than ``meter``: bar index to number of beats."""
    return {
        index: beats
        for index, measure in enumerate(measures)
        if (beats := measure_beats(measure, meter)) != meter
    }


def settled(position: float, meter: int, short: Mapping[int, int]) -> float:
    """A position moved out of the missing beats of a short bar, to the next bar line."""
    if not short:
        return position
    bar = int(position // meter)
    beats = short.get(bar)
    if beats is not None and position - bar * meter >= beats - _NEAR:
        return float((bar + 1) * meter)
    return position


def beats_between(start: float, end: float, meter: int, short: Mapping[int, int]) -> float:
    """The beats that really pass between two positions."""
    missing = 0.0
    for bar, beats in short.items():
        missing += max(0.0, min(end, (bar + 1) * meter) - max(start, bar * meter + beats))
    return end - start - missing


def position_after(start: float, length: float, meter: int, short: Mapping[int, int]) -> float:
    """The position ``length`` real beats after ``start``."""
    end = settled(start, meter, short) + length
    for bar in sorted(short):
        if bar * meter + short[bar] <= start:
            continue
        if end > bar * meter + short[bar] - _NEAR:
            end += meter - short[bar]
        else:
            break
    return end


def bar_times(measures: Sequence[Mapping[str, Any]], meter: int) -> tuple[list[float], list[float], list[int]]:
    """When every bar starts and ends in the recording, and how many beats it has.

    Raises ``ValueError`` when the bars carry no usable times.
    """
    times = [(item.get("startSeconds"), item.get("endSeconds")) for item in measures]
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for pair in times for value in pair):
        raise ValueError("The bars of the score have no usable times.")
    starts, ends = [float(start) for start, _end in times], [float(end) for _start, end in times]
    if any(not math.isfinite(value) for value in (*starts, *ends)) or any(b <= a for a, b in zip(starts, ends)):
        raise ValueError("The bars of the score have no usable times.")
    lengths = [measure_beats(item, meter) for item in measures]
    if len(measures) > 1 and starts[0] <= 0.0:
        # A recording that opens inside bar 1 has that bar cut off at 0 s. Its
        # beats are as long as those of bar 2, counted back from its end.
        beat = (ends[1] - starts[1]) / lengths[1]
        if ends[0] - starts[0] < 0.9 * beat * lengths[0]:
            starts[0] = ends[0] - beat * lengths[0]
    return starts, ends, lengths


__all__ = ["SHORT_BAR_KEY", "bar_times", "beats_between", "measure_beats", "position_after", "settled", "short_bars"]
