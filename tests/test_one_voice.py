"""A voice and a bass are written one note at a time (Cycle 126)."""

from __future__ import annotations

import pytest

from app.one_voice import write_one_voice
from app.score_construction import build_score_document, score_to_musicxml_text


def played(name, start, end, midi=60, confidence=0.8, kind="vocals"):
    """A raw event at 120 beats per minute, times in seconds."""
    return {"id": name, "sourceKind": kind, "startSeconds": start, "endSeconds": end, "midiNote": midi,
            "midiPitch": float(midi), "confidence": confidence, "warnings": []}


def on_grid(name, raw, end, place, *, seconds=0.8, confidence=0.8):
    """A rounded note; raw and written positions in beats."""
    return {"id": name, "rawStartBeat": raw, "startSeconds": raw * seconds, "endSeconds": end * seconds, "confidence": confidence,
            "quantizedStartBeat": place, "quantizedEndBeat": max(place + 0.5, round(end * 2) / 2)}


def written(notes, **options):
    kept, left_out = write_one_voice(notes, **{"unit": 0.5, **options})
    return [(note["id"], note["quantizedStartBeat"], note["quantizedEndBeat"]) for note in kept], [note["id"] for note in left_out]


def test_a_slide_into_a_note_is_left_out() -> None:
    assert written([on_grid("slide", 0.9, 1.04, 1.0), on_grid("note", 1.1, 3.0, 1.0)]) == ([("note", 1.0, 3.0)], ["slide"])


def test_two_real_notes_on_one_place_move_apart_where_there_is_room() -> None:
    early = [on_grid("a", 0.76, 1.0, 1.0), on_grid("b", 1.0, 1.5, 1.0)]
    assert written(early) == ([("a", 0.5, 1.0), ("b", 1.0, 1.5)], [])
    late = [on_grid("before", 0.5, 0.9, 0.5), on_grid("a", 0.98, 1.24, 1.0), on_grid("b", 1.24, 1.6, 1.0)]
    assert written(late) == ([("before", 0.5, 1.0), ("a", 1.0, 1.5), ("b", 1.5, 2.0)], [])


def test_without_room_the_longer_note_stays() -> None:
    line = [on_grid("before", 0.5, 0.75, 0.5), on_grid("a", 0.78, 1.0, 1.0), on_grid("b", 1.0, 1.45, 1.0), on_grid("after", 1.5, 2.0, 1.5)]
    kept, left_out = written(line)
    assert [name for name, *_ in kept] == ["before", "b", "after"] and left_out == ["a"]


def test_no_note_moves_into_a_triplet_or_a_missing_beat() -> None:
    pair = lambda: [on_grid("a", 0.76, 1.05, 1.0), on_grid("b", 1.0, 1.5, 1.0)]  # noqa: E731
    assert written(pair(), fixed_beats={0, 1})[1] == ["a"]
    assert written(pair(), usable=lambda beat: beat >= 1.0) == ([("b", 1.0, 1.5)], ["a"])
    assert written([on_grid("a", 0.0, 0.3, 0.0), on_grid("b", 0.2, 0.6, 0.0)])[0] == [("a", 0.0, 0.5), ("b", 0.5, 1.0)]


def test_a_note_ends_where_the_next_one_begins() -> None:
    assert written([on_grid("a", 0.0, 2.0, 0.0), on_grid("b", 1.0, 2.0, 1.0)])[0] == [("a", 0.0, 1.0), ("b", 1.0, 2.0)]


@pytest.mark.parametrize("kind", ["vocals", "bass", "mix_melody", "mix_bass"])
def test_the_score_has_no_chords_in_one_voice(kind) -> None:
    events = [
        played("slide", 0.96, 1.04, 57, kind=kind), played("note", 1.06, 2.0, 59, kind=kind),
        played("long", 2.0, 3.2, 55, kind=kind), played("next", 3.0, 4.0, 52, kind=kind),
    ]
    document = build_score_document(events, tempo_bpm=120.0, beats_per_measure=4)
    notes = [note for measure in document["measures"] for note in measure["notes"]]
    assert [note["id"] for note in notes] == ["note", "long", "next"] and document["noteCount"] == 3
    assert [note["quantizedEndBeat"] for note in notes[:2]] == [notes[1]["quantizedBeat"], notes[2]["quantizedBeat"]]
    assert any(text.startswith("1 note too close to another one of the same voice") for text in document["warnings"])
    assert "<chord" not in score_to_musicxml_text(document)
    assert events[0] == played("slide", 0.96, 1.04, 57, kind=kind)  # the raw event is as it was


@pytest.mark.parametrize("kind", ["other", "mix_chords", "full_mix"])
def test_chords_stay_chords(kind) -> None:
    events = [played("a", 1.0, 2.0, 60, kind=kind), played("b", 1.0, 2.0, 64, kind=kind)]
    document = build_score_document(events, tempo_bpm=120.0, beats_per_measure=4)
    assert document["noteCount"] == 2 and "<chord" in score_to_musicxml_text(document)
