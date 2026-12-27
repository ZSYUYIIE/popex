"""Wording shared by a score's review notes, and which of them are true of every draft.

Notes are saved with a score as plain sentences. Most tell a musician something
about this song. A few describe how every draft is written; those are listed
apart, so that they do not bury the others.
"""

from __future__ import annotations

from collections.abc import Iterable

# How the sentences begin that hold for every draft, in the current and in earlier wordings.
_EVERY_DRAFT = (
    "Chord symbols are suggestions",
    "Drums are written as",
    "Written note lengths are rounded",
    "The accompaniment holds",
    "The bass tablature follows the lowest line",
    "Tablature positions are suggestions",
    # Scores drafted before Cycle 112.
    "Drum notation shows broad voices",
    "The accompaniment reduction collects",
    "There is no separated bass stem",
)
_EVERY_DRAFT_PARTS = (
    "carry an editable-interpretation part label",
    "other note(s) start on the grid but their written length differs",
    "they are candidates to review, not confirmed harmony",
)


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


__all__ = ["counted", "of_every_draft", "share"]
