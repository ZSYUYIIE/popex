"""Where the beats of one draft are in another draft of the same recording.

A musician writes a note on beat 3 of bar 12. Then the bar lines are moved, or
the tempo turns out to be twice as fast, and the song is drafted again: that
moment now has another bar, another beat or another length. What stays is the
recording, so a bar is described by its seconds and every place in it is found
again through them. Both drafts count the same music, so their beats differ by
a plain ratio and by whole or half beats; whatever does not fit that is no
place in the new draft, and is not guessed.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.short_bars import bar_times, measure_beats

# The description of a bar: when it ends, how long its beats last, and how many it has.
BAR_KEYS = ("barEndSeconds", "beatSeconds", "barBeats")
# How many beats of the new draft one beat of the old one can be.
_RATIOS = (0.5, 2 / 3, 1.0, 1.5, 2.0)
_RATIO_NEAR = 0.1
# The same bar, if it has as many beats that are about as long.
_SAME_BEAT = 0.25
# The beats of two drafts can lie this share of a step beside each other.
_BESIDE = 0.4
# A bar line that moved by less than this share of a bar is still the one that was meant.
_CLEARLY_NEAREST = 0.41
_EPS = 1e-6


class RecordedBars:
    """The bars of one draft in the time of its recording."""

    def __init__(self, document: Mapping[str, Any]) -> None:
        measures = document["measures"]
        self.meter = document["timing"]["beatsPerMeasure"]
        try:
            self.starts, self.ends, self.lengths = bar_times(measures, self.meter)
        except ValueError:
            self.starts = [float(measure["startSeconds"]) for measure in measures]
            self.ends = [float(measure["endSeconds"]) for measure in measures]
            self.lengths = [measure_beats(measure, self.meter) for measure in measures]

    def describe(self, bar: int) -> dict[str, float]:
        return {
            "barEndSeconds": round(max(0.0, self.ends[bar]), 4),
            "beatSeconds": round(self._beat(bar), 6),
            "barBeats": self.lengths[bar],
        }

    def _beat(self, bar: int) -> float:
        return (self.ends[bar] - self.starts[bar]) / self.lengths[bar]

    def _at(self, seconds: float) -> tuple[int, float]:
        bar = max(0, bisect_right(self.starts, seconds) - 1)
        return bar, (seconds - self.starts[bar]) / self._beat(bar)

    def _settled(self, bar: int, beat: float) -> tuple[int, float] | None:
        """A place beyond the bar it was reckoned from, in the bar that it is in."""
        while bar < len(self.lengths) and beat >= self.lengths[bar] - _EPS:
            bar, beat = bar + 1, beat - self.lengths[bar]
        while beat < -_EPS and bar > 0:
            bar, beat = bar - 1, beat + self.lengths[bar - 1]
        return None if beat < -_EPS or bar >= len(self.lengths) else (bar, max(0.0, beat))

    def find(self, described: Mapping[str, float]) -> FoundBar | None:
        """The same stretch of the recording in this draft, or ``None`` when its beats do not fit."""
        beat, beats = described["beatSeconds"], described["barBeats"]
        start = described["barEndSeconds"] - beats * beat
        middle, _beat = self._at(start + beat * beats / 2)
        ratio = beat / self._beat(middle)
        bar, local = self._at(start)
        first = self._settled(bar, round(local))
        if (
            first is not None and first[1] == 0 and abs(local - round(local)) <= _SAME_BEAT
            and self.lengths[first[0]] == beats and abs(ratio - 1) <= _SAME_BEAT
        ):
            return FoundBar(self, start, beat, beats, 1.0, 0.0, first[0])
        times = min(_RATIOS, key=lambda known: abs(ratio / known - 1))
        step = 0.5 if times >= 1 else 0.25
        beside = local - round(local / step) * step
        if abs(ratio / times - 1) > _RATIO_NEAR or abs(beside) > _BESIDE * step:
            return None
        return FoundBar(self, start, beat, beats, times, beside, None)

    def nearest(self, described: Mapping[str, float]) -> int | None:
        """The bar that starts closest to the start of an older bar, or ``None`` when that is no clear choice."""
        start = described["barEndSeconds"] - described["barBeats"] * described["beatSeconds"]
        bar = min(range(len(self.starts)), key=lambda index: abs(self.starts[index] - start))
        shorter = min(self.ends[bar] - self.starts[bar], described["barBeats"] * described["beatSeconds"])
        return bar if abs(self.starts[bar] - start) <= _CLEARLY_NEAREST * shorter else None


@dataclass(frozen=True)
class FoundBar:
    """One bar of an older draft, laid over the bars of this one."""

    bars: RecordedBars
    start: float
    beat: float
    beats: float
    times: float  # beats of this draft in one beat of the older one
    beside: float
    same: int | None  # the bar, if it is a bar here too

    def place(self, beat: float) -> tuple[int, float] | None:
        """The bar and beat here of a beat of the older bar, or ``None`` when nothing is written there."""
        if self.same is not None:
            return self.same, beat
        step = 0.5 if self.times >= 1 else 0.25
        bar, local = self.bars._at(self.start + beat * self.beat)
        local -= self.beside
        written = beat * self.times
        found = written + round((local - written) / step) * step
        if abs(found - local) > _BESIDE * step:
            return None
        place = self.bars._settled(bar, round(found * 24) / 24)
        on_grid = abs(found * 24 - round(found * 24)) < 1e-4 and (round(found * 24) % 3 == 0 or round(found * 24) % 4 == 0)
        return place if on_grid else None

    @property
    def ends_the_song(self) -> bool:
        """Whether this draft stops before the older bar does."""
        return self.start + self.beats * self.beat >= self.bars.ends[-1] - _BESIDE * self.beat

    def length(self, place: float, beats: float) -> float:
        """How long a note lasts here that starts at ``place`` of its bar: as long as in the recording, or the nearest value."""
        if self.times == 1:
            return beats
        parts = beats * self.times * 24
        end = round(place * 24 + parts)
        if abs(parts - round(parts)) < 1e-4 and (end % 3 == 0 or end % 4 == 0):
            return round(parts) / 24
        start = round(place * 24)
        step = 6 if start % 6 == 0 else 4 if start % 4 == 0 else 3
        return max(1, round(parts / step)) * step / 24


__all__ = ["BAR_KEYS", "FoundBar", "RecordedBars"]
