"""How each beat of a line is divided: in one, two, four, three or six.

People do not play on a grid. They come in a little early or late, lean on one
note and hurry the next, and every player and every instrument does so in its
own way. A fixed tolerance cannot tell a loosely played eighth from a sixteenth.
Here every beat gets the division that explains its onsets best, given how
exactly this line is played, what the beats beside it do, and what the other
lines do at the same time:

- An onset lies near one of the places of a division, off by about as much as
  the notes of its line usually are.
- A finer division has more places, so it is less surprising that an onset is
  near one. But then something should start on most of them, above all on the
  beat itself.
- Two onsets on one place are unlikely.
- A beat is mostly divided like the one before.
- Lines that play together seldom play three against two.

How exactly a line is played, how late it is as a whole and how often it uses
each division are learned from the line itself, in a few rounds. The numbers
below come from songs of the OpenScore Lieder corpus (CC0) with made-up human
timing; they hardly matter one by one. See docs/rhythm-grids.md.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
import math

#: Parts of a beat and how often a beat is divided so, before the line itself is known.
_USUAL = {1: 0.17, 2: 0.44, 4: 0.28, 3: 0.08, 6: 0.03}
DIVISIONS = tuple(_USUAL)
#: How often something starts on each place of a beat that is divided so. The last place is the next beat.
_PLAYED = {
    1: (0.90,),
    2: (0.75, 0.90),
    4: (0.80, 0.55, 0.68, 0.85),
    3: (0.85, 0.85, 0.88),
    6: (0.85, 0.27, 0.80, 0.85, 0.85, 0.33),
}
_IN_THREE = frozenset({3, 6})
#: The shortest note of a division that can be read.
_SHORTEST_SECONDS = {1: 0.0, 2: 0.0, 4: 0.075, 3: 0.090, 6: 0.075}
#: A note this part of a beat before a beat still belongs to it: half the way to the last sixth.
_BEFORE_THE_BEAT = 1.0 / 12.0
#: Notes that start this close together are one chord.
_TOGETHER_SECONDS = 0.045
#: How far notes usually are from their place, the least and the most believed of a line.
_USUAL_SPREAD, _LEAST_SPREAD, _MOST_SPREAD = 0.022, 0.009, 0.060
#: A line as a whole is at most this late or early. Learning starts from the likeliest of a few values, since triplets
#: that are all 50 ms late look much like loose sixteenths.
_MOST_LATE = 0.060
_FIRST_LATE = (0.0, -0.025, 0.025, -0.050, 0.050)
#: One onset in fifty has nothing to do with any division (an ornament, a wrong note).
_STRAY_SHARE = 0.02
_SAME_PLACE = math.exp(-1.2)
#: What it is worth, as a logarithm, that a beat is divided like the one before, and that both are in two or both in three.
_LIKE_BEFORE, _KIN_TO_BEFORE = 0.54, 1.0
_KIN_TO_OTHERS = 0.2
#: The usual shares weigh as much as this many beats of the line, the usual spread as this many notes.
_USUAL_BEATS, _USUAL_NOTES = 13.0, 20.0
_ROUNDS = 3


def beat_seconds(beat: int, seconds_at: Callable[[float], float]) -> float:
    """How long a beat lasts; never nothing."""
    return max(1e-3, seconds_at(float(beat + 1)) - seconds_at(float(beat)))


def in_time(raw: float, late: float, seconds_at: Callable[[float], float]) -> tuple[int, float]:
    """The beat a note of a line belongs to and where it is without the lateness of its line, in beats.

    A note a little before a beat belongs to that beat, not to the end of the one before.
    """
    raw -= max(-0.5, min(0.5, late / beat_seconds(math.floor(raw), seconds_at)))
    return math.floor(raw + _BEFORE_THE_BEAT), raw


def _kin(first: int, second: int) -> bool:
    return (first in _IN_THREE) == (second in _IN_THREE)


class _Line:
    """The onsets of one line, chords as one, by the beat they fall in."""

    def __init__(self, onsets: Iterable[float], seconds_at: Callable[[float], float]) -> None:
        self.seconds_at = seconds_at
        self.chords: list[float] = []
        chord: list[float] = []
        began = -math.inf
        for raw in [*sorted(onsets), math.inf]:
            seconds = seconds_at(raw) if raw < math.inf else math.inf
            if chord and seconds - began >= _TOGETHER_SECONDS:
                self.chords.append(sum(chord) / len(chord))
                chord = []
            if not chord:
                began = seconds
            chord.append(raw)
        self.spread = _USUAL_SPREAD
        self.be_late(0.0)
        self.shares = dict(_USUAL)
        self.divided: dict[int, int] = {}

    def be_late(self, late: float) -> None:
        """Take the whole line for so many seconds late."""
        self.late = late
        self.by_beat: dict[int, list[float]] = defaultdict(list)
        for raw in self.chords:
            beat, place = in_time(raw, late, self.seconds_at)
            self.by_beat[beat].append(place - beat)

    def moves(self, beat: int) -> bool:
        """Whether something starts inside the beat."""
        return any(0.08 < place < 0.92 for place in self.by_beat.get(beat, ()))

    def fits(self, beat: int, parts: int, seconds: float) -> float:
        """How well a division explains the onsets of a beat, as a logarithm."""
        if parts > 1 and seconds / parts < _SHORTEST_SECONDS[parts]:
            return -math.inf
        total = 0.0
        taken: set[int] = set()
        played = _PLAYED[parts]
        for place in self.by_beat.get(beat, ()):
            slot = round(place * parts)
            off = (place - slot / parts) * seconds / self.spread
            near = math.exp(-0.5 * off * off) / (self.spread * math.sqrt(2.0 * math.pi)) * seconds
            if slot in taken:
                near *= _SAME_PLACE
            taken.add(slot)
            total += math.log((1.0 - _STRAY_SHARE) * near + _STRAY_SHARE)
        for slot, share in enumerate(played):
            total += math.log(share if slot in taken else 1.0 - share)
        return total

    def learn(self, length: Mapping[int, float], allowed: Iterable[int]) -> None:
        """How exactly, how late and how finely divided the line is played, as it is divided now."""
        used: Counter[int] = Counter()
        off = []
        for beat, places in self.by_beat.items():
            parts = self.divided[beat]
            used[parts] += 1
            for place in places:
                off.append((place - round(place * parts) / parts) * length[beat] + self.late)
        off.sort()
        middle = off[len(off) // 2]
        spread = sorted(abs(value - middle) for value in off)[int(0.68 * len(off))]
        count = len(off)
        learned = math.sqrt((count * spread**2 + _USUAL_NOTES * _USUAL_SPREAD**2) / (count + _USUAL_NOTES))
        self.spread = min(_MOST_SPREAD, max(_LEAST_SPREAD, learned))
        self.be_late(max(-_MOST_LATE, min(_MOST_LATE, middle)) * count / (count + 8.0))
        beats = sum(used.values())
        self.shares = {
            parts: (used[parts] + _USUAL_BEATS * _USUAL[parts]) / (beats + _USUAL_BEATS) for parts in allowed
        }


def _divide(
    line: _Line, others: list[_Line], length: Mapping[int, float], allowed: tuple[int, ...]
) -> tuple[float, dict[int, int]]:
    """The likeliest division of every beat, all beats together, and how likely it is, as a logarithm."""
    beats = sorted(length)
    came_from: list[dict[int, int]] = []
    best: dict[int, float] = {}
    for beat in beats:
        now, sources = {}, {}
        for parts in allowed:
            value = math.log(line.shares[parts])
            if beat in line.by_beat:
                value += line.fits(beat, parts, length[beat])
            for other in others:
                if other.divided and other.moves(beat):
                    value += _KIN_TO_OTHERS if _kin(parts, other.divided[beat]) else -_KIN_TO_OTHERS
            if best:
                reached = {
                    before: score + _LIKE_BEFORE * (before == parts) + _KIN_TO_BEFORE * _kin(before, parts)
                    for before, score in best.items()
                }
                sources[parts] = max(reached, key=reached.__getitem__)
                value += reached[sources[parts]]
            now[parts] = value
        came_from.append(sources)
        best = now
    parts = max(best, key=best.__getitem__)
    likely = best[parts]
    chosen = {}
    for beat, sources in zip(reversed(beats), reversed(came_from)):
        chosen[beat] = parts
        parts = sources.get(parts, parts)
    return likely, chosen


def _start(line: _Line, others: list[_Line], length: Mapping[int, float], allowed: tuple[int, ...]) -> dict[int, int]:
    """The first division of a line, with the lateness that explains its notes best."""
    tried = []
    for late in _FIRST_LATE:
        line.be_late(late)
        likely, divided = _divide(line, others, length, allowed)
        tried.append((likely, late, divided))
    _likely, late, divided = max(tried, key=lambda item: item[0])
    line.be_late(late)
    return divided


def divide_beats(
    lines: Mapping[str, Iterable[float]],
    seconds_at: Callable[[float], float],
    *,
    never_in_three: Iterable[str] = (),
) -> dict[str, tuple[dict[int, int], float]]:
    """For every line the division of its beats and how many seconds it is late.

    ``lines`` hold where notes start, in beats; ``seconds_at`` tells the time of a
    beat. A line in ``never_in_three`` gets no triplets.
    """
    known = {name: _Line(onsets, seconds_at) for name, onsets in lines.items()}
    known = {name: line for name, line in known.items() if line.chords}
    if not known:
        return {}
    # One beat more to either side, since the lateness of a line can move its notes across a beat.
    first = min(beat for line in known.values() for beat in line.by_beat) - 1
    last = max(beat for line in known.values() for beat in line.by_beat) + 1
    length = {beat: beat_seconds(beat, seconds_at) for beat in range(first, last + 1)}
    straight = tuple(parts for parts in DIVISIONS if parts not in _IN_THREE)
    never = frozenset(never_in_three)
    for again in range(_ROUNDS):
        for name, line in known.items():
            allowed = straight if name in never else DIVISIONS
            others = [other for key, other in known.items() if key != name]
            line.divided = _divide(line, others, length, allowed)[1] if again else _start(line, others, length, allowed)
            line.learn(length, allowed)
    return {name: (line.divided, line.late) for name, line in known.items()}


__all__ = ["DIVISIONS", "beat_seconds", "divide_beats", "in_time"]
