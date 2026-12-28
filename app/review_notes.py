"""Wording shared by a score's review notes, and which of them come first or are true of every draft.

Notes are saved with a score as plain sentences. Some name a choice that can put
a whole draft right, such as where beat 1 is; they come first. Others describe
how every draft is written; those are listed apart, so that they do not bury the
rest. What counts as true of every draft was counted in 52 drafts of pop songs
(docs/review-notes.md).
"""

from __future__ import annotations

from collections.abc import Iterable
import re

# How the sentences begin that hold for every draft, in the current and in earlier wordings.
_EVERY_DRAFT = (
    "Chord symbols are suggestions",
    "Drums are written as",
    "Written note lengths are rounded",
    "The accompaniment holds",
    "The bass tablature follows the lowest line",
    "Tablature positions are suggestions",
    "The bar length comes from where",
    "The chord changes inside",
    # Scores drafted before Cycle 112.
    "Drum notation shows broad voices",
    "The accompaniment reduction collects",
    "There is no separated bass stem",
)
_EVERY_DRAFT_PARTS = (
    "carry an editable-interpretation part label",
    "other note(s) start on the grid but their written length differs",
    "they are candidates to review, not confirmed harmony",
    "heard in two pieces and",
    "on the same written place as another hit of the same drum",
    "overtones or echoes of other notes, and",
    "an overtone or an echo of other notes, and",
    "probably the drum itself; the notation",
    "in the accompaniment are probably overtones of other notes; the notation",
    "in the accompaniment is probably an overtone of other notes; the notation",
)
# What a musician can do about this song, the most far-reaching first: an answer to a choice they made, a draft that
# is out of date, how the song is counted, and then every other choice.
# That a beat was counted twice as fast at first is on two of three drafts, and says nothing about whether the tempo is
# right: it is wrong in 3 of 110 drafts with the note and in 4 of 68 without it (docs/review-notes.md).
_NO_NEED_TO_ACT = re.compile(r"^The beat was first counted twice as fast\b")
_TO_ACT_ON = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    r"^You chose \d",
    r"\bdraft it again\b",
    r"\bmove the bar lines\b|\bset the tempo\b|\btap (?:the|every) beat\b|\bunder time signature\b|\bunder how the song is counted\b|\bcount\b",
    r"\bchoose\b|\btune to\b",
))


def counted(number: int, noun: str, plural: str | None = None) -> str:
    """``1 note`` or ``3 notes``."""
    return f"{number} {noun if number == 1 else plural or noun + 's'}"


def share(number: int, total: int, noun: str) -> str:
    """``3 of 7 bars have``, ``1 of 7 bars has`` or ``no bar has``."""
    if not number:
        return f"no {noun} has"
    return f"{number} of {counted(total, noun)} {'has' if number == 1 else 'have'}"


def of_every_draft(notes: Iterable[str]) -> list[str]:
    """The notes that describe how every draft is written, in their order."""
    return [
        note for note in notes
        if note.startswith(_EVERY_DRAFT) or any(part in note for part in _EVERY_DRAFT_PARTS)
    ]


def to_act_on(notes: Iterable[str]) -> list[str]:
    """The notes of this song that name something to do, the most far-reaching first."""
    notes = list(notes)
    general = set(of_every_draft(notes))
    ranked = [
        (next((rank for rank, pattern in enumerate(_TO_ACT_ON) if pattern.search(note)), None), note)
        for note in notes if note not in general and not _NO_NEED_TO_ACT.match(note)
    ]
    return [note for rank, note in sorted((item for item in ranked if item[0] is not None), key=lambda item: item[0])]


__all__ = ["counted", "of_every_draft", "share", "to_act_on"]
