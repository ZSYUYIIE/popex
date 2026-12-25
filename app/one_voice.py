"""One voice sings, and one bass string sounds, one note at a time.

A singer who slides into a note, or a bass player who touches a string on the
way, makes a sound of a tenth of a second before the note that is meant. Both
round to the same place in the bar and would be written as a chord that nobody
can sing. Two real notes that are close together can round to one place too.

For the lines that are one voice, this decides after rounding which of them is
written there and whether the other one has a place beside it, and ends each
note where the next begins. Raw events are never changed.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any

#: Source lines that hold one voice. Chords live in "other" and "mix_chords", and
#: "full_mix" is whatever a pitch tracker follows in a recording as a whole.
ONE_VOICE_KINDS = frozenset({"vocals", "bass", "mix_melody", "mix_bass"})
#: A sound this short before a longer note is a slide or a touch, not a note.
_TOUCH_SECONDS = 0.13
_TOUCH_BEFORE_SECONDS = 0.15
_TOUCH_SHARE = 0.7
#: A note may move to the next place of its grid when it was played at most this
#: much of a step away from there.
_NEAR_SHARE = 0.75


def _length(note: Mapping[str, Any]) -> float:
    return note["endSeconds"] - note["startSeconds"]


def is_touch(note: Mapping[str, Any], following: Mapping[str, Any]) -> bool:
    """Whether a sound is a slide into the next note, or a finger touching a string on the way to it."""
    return (
        _length(note) < _TOUCH_SECONDS
        and _length(note) < _TOUCH_SHARE * _length(following)
        and following["startSeconds"] - note["startSeconds"] < _TOUCH_BEFORE_SECONDS
    )


def write_one_voice(
    notes: Sequence[dict[str, Any]],
    *,
    unit: float,
    fixed_beats: Collection[int] = (),
    usable: Callable[[float], bool] = lambda beat: beat >= 0.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Give every place of one line to one note. Changes the notes; returns those kept and those left out.

    ``notes`` carry ``rawStartBeat``, ``quantizedStartBeat`` and
    ``quantizedEndBeat``. ``unit`` is the step of the line's grid; no note moves
    into or out of ``fixed_beats`` (beats written in triplets) or to a place
    that is not ``usable`` (the missing beats of a short bar).
    """
    line = sorted(notes, key=lambda note: (note["quantizedStartBeat"], note["startSeconds"], note["endSeconds"], note["id"]))
    kept: list[dict[str, Any]] = []
    left_out: list[dict[str, Any]] = []

    def free(beat: float) -> bool:
        return usable(beat) and int(beat // 1) not in fixed_beats

    for index, note in enumerate(line):
        previous = kept[-1] if kept else None
        if previous is None or note["quantizedStartBeat"] > previous["quantizedStartBeat"]:
            kept.append(note)
            continue
        # ``previous`` was played first; both are written on one place.
        place = note["quantizedStartBeat"]
        if is_touch(previous, note):
            left_out.append(previous)
            kept[-1] = note
            continue
        moves = []
        if place == previous["quantizedStartBeat"] and free(place):
            earlier, later = place - unit, place + unit
            if free(earlier) and (len(kept) < 2 or kept[-2]["quantizedStartBeat"] < earlier):
                moves.append((abs(previous["rawStartBeat"] - earlier), "earlier"))
            following = line[index + 1]["quantizedStartBeat"] if index + 1 < len(line) else None
            if free(later) and (following is None or following > later):
                moves.append((abs(note["rawStartBeat"] - later), "later"))
        away, move = min(moves, default=(unit, ""))
        if move and away <= _NEAR_SHARE * unit:
            if move == "earlier":
                previous["quantizedStartBeat"], previous["quantizedEndBeat"] = place - unit, place
            else:
                note["quantizedStartBeat"] = place + unit
                note["quantizedEndBeat"] = max(note["quantizedEndBeat"], place + 2 * unit)
            kept.append(note)
            continue
        longer = max((previous, note), key=lambda item: (_length(item), item["confidence"]))
        left_out.append(note if longer is previous else previous)
        kept[-1] = longer
    for note, following in zip(kept, kept[1:]):
        note["quantizedEndBeat"] = min(note["quantizedEndBeat"], following["quantizedStartBeat"])
    return kept, left_out


__all__ = ["ONE_VOICE_KINDS", "is_touch", "write_one_voice"]
