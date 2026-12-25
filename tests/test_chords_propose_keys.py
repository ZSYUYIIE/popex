"""Chords may propose a change of key, and the notes have to agree (Cycle 204, #519)."""

from __future__ import annotations

import numpy as np

from app.key_changes import key_parts
from app.tonal_context import _chords_by_bar

G_MAJOR, E_FLAT = 7, 3


def bars(*parts: tuple[int, dict[int, float]]) -> np.ndarray:
    """So many bars with so much of each pitch class."""
    rows = [np.array([tones.get(tone, 0.0) for tone in range(12)]) for count, tones in parts for _ in range(count)]
    return np.array(rows)


def triads(*parts: tuple[int, int]) -> np.ndarray:
    """So many bars under I, vi, IV and V of a key, one chord a bar."""
    rows = []
    for count, key in parts:
        for bar in range(count):
            root, third = ((0, 4), (9, 3), (5, 4), (7, 4))[bar % 4]
            rows.append([1 / 3 if (tone - key - root) % 12 in (0, third, 7) else 0.0 for tone in range(12)])
    return np.array(rows)


# Notes that both keys share, and a little of what tells them apart.
VERSE = {7: 1.0, 0: 1.0, 2: 1.0, 11: 0.3, 9: 0.6, 4: 0.3}
MIDDLE = {7: 1.0, 0: 1.0, 2: 0.6, 3: 0.5, 10: 0.5, 5: 0.6}


def test_a_short_middle_part_is_found_with_its_chords() -> None:
    notes = bars((16, VERSE), (9, MIDDLE))
    chords = triads((16, G_MAJOR), (9, E_FLAT))
    assert len(key_parts(notes)) == 1
    parts = key_parts(notes, chords)
    assert [first for first, _signature in parts] == [0, 16]
    assert [signature for _first, signature in parts] == [G_MAJOR, E_FLAT]


def test_chords_alone_change_nothing() -> None:
    # The chords wander off for ten bars, as in a sonata, and the notes stay where they were.
    notes = bars((26, VERSE))
    chords = triads((16, G_MAJOR), (10, E_FLAT))
    assert key_parts(notes, chords) == key_parts(notes)


def test_a_change_that_the_notes_find_stays_as_it_was() -> None:
    clear = {7: 1.0, 11: 1.0, 2: 1.0, 6: 1.0}, {8: 1.0, 0: 1.0, 3: 1.0, 7: 1.0}
    notes = bars((20, clear[0]), (12, clear[1]))
    assert len(key_parts(notes)) == 2
    assert key_parts(notes, triads((32, G_MAJOR))) == key_parts(notes)


def test_chords_by_bar() -> None:
    entry = lambda symbol, start, end, unresolved=False: {  # noqa: E731
        "symbol": symbol, "startBeat": start, "endBeat": end, "unresolved": unresolved,
    }
    rows = _chords_by_bar([
        {"harmony": [entry("Am7", 0.0, 4.0)]}, {"harmony": [entry("C", 0.0, 2.0), entry(None, 2.0, 4.0, True)]}, {"harmony": []}, {},
    ])
    assert np.flatnonzero(rows[0]).tolist() == [0, 4, 9] and np.isclose(rows[0].sum(), 1)
    assert np.flatnonzero(rows[1]).tolist() == [0, 4, 7] and np.isclose(rows[1].sum(), 0.5)
    assert not rows[2:].any()
