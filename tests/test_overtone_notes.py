"""Faint overtones are left out of the accompaniment notation (Cycle 111)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from app.score_construction import build_score_document, faint_overtones, plan_score_parts, score_to_midi_bytes, score_to_musicxml_text
from midi_reader import read_midi
from test_score_construction import _note


def heard(note_id: str, midi: int, confidence: float = 0.8, kind: str = "mix_chords", start: float = 0.0, end: float = 1.0) -> dict:
    return {
        "id": note_id, "midiNote": midi, "confidence": confidence, "sourceKind": kind,
        "quantizedBeat": start, "quantizedEndBeat": end,
    }


SONG = [heard("tune", 74, kind="mix_melody"), heard("chord", 64), heard("low", 40, kind="mix_bass")]


@pytest.mark.parametrize("above", [24, 28, 31])
def test_a_faint_high_note_over_a_sounding_one_is_an_overtone(above: int) -> None:
    assert faint_overtones([*SONG, heard("ghost", 64 + above, 0.3)]) == {"ghost"}


@pytest.mark.parametrize(
    "note",
    [
        heard("x", 88, 0.45),  # not faint
        heard("x", 83, 0.3),  # not that high
        heard("x", 90, 0.3),  # no overtone of anything that sounds
        heard("x", 88, 0.3, start=2.0, end=3.0),  # nothing sounds under it
        heard("x", 88, 0.3, kind="mix_melody"),  # the tune itself
        heard("x", 88, 0.3, kind="other"),  # a separated stem
    ],
)
def test_other_notes_stay(note: dict) -> None:
    assert faint_overtones([*SONG, note]) == frozenset()


def test_a_song_with_strong_high_notes_keeps_its_faint_ones() -> None:
    ghost = heard("ghost", 88, 0.3)
    strong = heard("strong", 91, 0.7, start=4.0, end=5.0)
    assert faint_overtones([*SONG, ghost, strong]) == frozenset()
    more = heard("ghost2", 88, 0.3, start=0.5, end=1.0)
    assert faint_overtones([*SONG, ghost, more, strong]) == {"ghost", "ghost2"}


def test_a_high_note_without_a_melody_under_it_stays() -> None:
    assert faint_overtones([heard("chord", 64), heard("ghost", 88, 0.3)]) == frozenset()


def test_the_notation_leaves_it_out_and_midi_keeps_it() -> None:
    events = [
        _note("tune", 0.0, 1.0, 74, source_kind="mix_melody"),
        _note("chord", 0.0, 1.0, 64, source_kind="mix_chords"),
        _note("ghost", 0.0, 1.0, 88, 0.3, source_kind="mix_chords"),
    ]
    document = build_score_document(events, tempo_bpm=120.0)
    for measure in document["measures"]:
        for note in measure["notes"]:
            note["tab"] = None
    document["scoreParts"] = plan_score_parts([n for m in document["measures"] for n in m["notes"]])
    written = {
        (n.findtext("pitch/step"), n.findtext("pitch/octave"))
        for n in ET.fromstring(score_to_musicxml_text(document)).iter("note") if n.find("pitch") is not None
    }
    assert ("E", "6") not in written and {("D", "5"), ("E", "4")} <= written
    midi = read_midi(score_to_midi_bytes(document))
    assert any(data[0] == 88 for track in midi.tracks for _t, status, data in track.channel if status & 0xF0 == 0x90)
