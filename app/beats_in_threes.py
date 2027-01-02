"""Songs in four whose beats divide in three: 12/8, or 6/8.

A beat tracker follows the slow beat of a ballad in 12/8 and finds four of them in a bar, so the song looks
like 4/4. Its other notes then start a third or two thirds of the way to the next beat, where 4/4 has no place
for them but triplets, and swing has only the second. In 909 pop songs one in fifty has more than four in five
of its off-beat notes on thirds, on both of them; in nearly all others it is fewer than two in five.

Without drums the beats and the notes are less exact, so fewer notes land on the thirds of a song in 6/8. There it is
enough that more of them do than on the quarters of the beat (:func:`more_on_thirds`), and the song is then followed
again in eighths (:mod:`app.chosen_six_eight`). See docs/free-bars.md.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.beat_grid import EARLY_BEATS, BeatGrid
from app.tapped_beats import quarters_from_dotted

#: This share of the notes between the beats lies on a third of the beat, ...
_ON_THIRDS = 0.6
#: ... and this share on the less common one. In a shuffle the first third is hardly ever played.
_ON_EACH_THIRD = 0.1
_NEAR = 0.055  # beats
_ON_THE_BEAT = 0.1
_LEAST_ON_THIRDS = 24
#: Without drums: how near a note is to a third or a quarter of the beat, and the least share of all notes that
#: lies on the first third. In a shuffle it is one or two in a hundred.
_NEAR_WITHOUT_DRUMS = 0.07
_ON_FIRST_THIRD = 0.03
#: So many where the eighths are too fast to be followed by themselves, as in a presto. A fast shuffle stays below it.
_ON_FIRST_FAST_THIRD = 0.08
#: Three notes to a faster beat are mostly the triplets of a song in four.
_FASTEST_BEAT = 120.0
#: Metal in 12/8 is faster, up to this. There so much on the thirds is enough if the drums divide the beat in three too.
_FASTEST_IN_THREES = 145.0
_ON_THIRDS_WITH_THE_DRUMS = 0.45


def in_threes(positions: Sequence[float], tempo_bpm: float, *, drummed: bool = False) -> bool:
    """Whether notes at these places, in beats, divide the beat in three all through the song.

    ``drummed`` says whether the drums do so, which counts for fast beats.
    """
    most = _ON_THIRDS_WITH_THE_DRUMS if drummed and tempo_bpm > _FASTEST_BEAT else _ON_THIRDS
    first = second = other = 0
    for position in positions:
        place = position % 1.0
        if min(place, 1.0 - place) <= _ON_THE_BEAT:
            continue
        if abs(place - 1 / 3) <= _NEAR:
            first += 1
        elif abs(place - 2 / 3) <= _NEAR:
            second += 1
        else:
            other += 1
    between = first + second + other
    return (
        tempo_bpm <= _FASTEST_IN_THREES
        and first + second >= max(_LEAST_ON_THIRDS, most * between)
        and min(first, second) >= _ON_EACH_THIRD * between
    )


def more_on_thirds(notes: Sequence[tuple[float, float]], tempo_bpm: float, *, fast: bool = False) -> bool:
    """Whether more notes start on thirds of a beat than on quarters or halves of it; each is a place in beats and a weight.

    With ``fast`` eighths the first third has to be clearer.
    """

    def share(place: float) -> float:
        return sum(weight for at, weight in notes if abs((at - place + 0.5) % 1.0 - 0.5) < _NEAR_WITHOUT_DRUMS) / whole

    whole = sum(weight for _at, weight in notes)
    if whole <= 0 or tempo_bpm > _FASTEST_BEAT:
        return False
    first, second = share(1 / 3), share(2 / 3)
    return (
        (first + second) * len(notes) >= _LEAST_ON_THIRDS
        and first >= (_ON_FIRST_FAST_THIRD if fast else _ON_FIRST_THIRD)
        and first + second > share(0.25) + share(0.5) + share(0.75)
    )


def grid_in_threes(grid: BeatGrid) -> BeatGrid | None:
    """The same bars with every beat as a dotted quarter, or ``None`` when their beats do not pair up.

    Four beats make a bar of 12/8, which is six quarter notes long. Where the song also has bars of two beats, all
    are written in 6/8, so that every one of them is a whole bar.
    """
    beats, _places = grid.real_beats()
    if grid.meter not in (2, 4) or any(count % 2 for count in grid.short.values()):
        return None
    whole = (len(beats) - 1) // 2 * 2
    meter = 6 if grid.meter == 4 and not grid.short else 3
    quarters = quarters_from_dotted(beats[: whole + 1])
    # The first half of a bar that begins before the recording can be over before it starts.
    while len(quarters) > 2 * meter and quarters[meter] <= EARLY_BEATS * (quarters[1] - quarters[0]):
        quarters = quarters[meter:]
    return BeatGrid(
        quarters,
        meter=meter,
        mode=grid.mode,
        tempo_bpm=grid.tempo_bpm * 1.5,
        bar_phase_source=grid.bar_phase_source,
        bar_phase_confidence=grid.bar_phase_confidence,
        onset_shift_seconds=grid.onset_shift_seconds,
        tracked_beats=grid.tracked_beats,
    )


__all__ = ["grid_in_threes", "in_threes", "more_on_thirds"]
