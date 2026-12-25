"""A held note keeps its string: later notes go on other strings where they can (Cycle 227)."""

from __future__ import annotations

from app.tablature import assign_tablature

OPEN_G, A3, B3 = 55, 57, 59


def note(note_id: str, midi: int, start: float, end: float | None = None) -> dict:
    item = {"id": note_id, "midiNote": midi, "quantizedBeat": start, "confidence": 0.8}
    if end is not None:
        item["quantizedEndBeat"] = end
    return item


def test_a_note_under_a_held_open_string_goes_on_another_string() -> None:
    result = assign_tablature([note("g", OPEN_G, 0.0, 2.0), note("a", A3, 1.0, 2.0)], "guitar", seconds_per_beat=0.5)
    assert result["g"] == {"status": "assigned", "string": 3, "fret": 0}
    assert result["a"]["status"] == "assigned" and result["a"]["string"] != 3


def test_a_note_that_has_ended_leaves_its_string_free() -> None:
    result = assign_tablature([note("g", OPEN_G, 0.0, 1.0), note("a", A3, 1.0, 2.0)], "guitar", seconds_per_beat=0.5)
    assert result["a"] == {"status": "assigned", "string": 3, "fret": 2}


def test_a_note_about_to_end_may_be_cut() -> None:
    # Held 0.05 s past the next note: the hand stays in first position.
    result = assign_tablature([note("g", OPEN_G, 0.0, 1.1), note("a", A3, 1.0, 2.0)], "guitar", seconds_per_beat=0.5)
    assert result["a"] == {"status": "assigned", "string": 3, "fret": 2}


def test_the_same_note_again_is_struck_on_its_string() -> None:
    result = assign_tablature([note("g", OPEN_G, 0.0, 2.0), note("g2", OPEN_G, 1.0, 2.0)], "guitar", seconds_per_beat=0.5)
    assert result["g"] == result["g2"] == {"status": "assigned", "string": 3, "fret": 0}


def test_a_ringing_line_keeps_its_notes_on_their_strings() -> None:
    notes = [note("g", OPEN_G, 0.0, 4.0), note("a", A3, 1.0, 4.0), note("b", B3, 2.0, 4.0)]
    result = assign_tablature(notes, "guitar", seconds_per_beat=0.5)
    strings = [result[name]["string"] for name in ("g", "a", "b")]
    assert len(set(strings)) == 3


def test_notes_without_an_end_are_fingered_as_before() -> None:
    result = assign_tablature([note("g", OPEN_G, 0.0), note("a", A3, 1.0)], "guitar", seconds_per_beat=0.5)
    assert result["a"] == {"status": "assigned", "string": 3, "fret": 2}
