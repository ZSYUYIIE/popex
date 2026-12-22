"""Drum hits heard as pitches are left out of the accompaniment notation (Cycle 76)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from app.score_construction import (
    build_score_document,
    likely_drum_sound,
    plan_score_parts,
    reading_reduction,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from midi_reader import read_midi
from test_score_construction import _note
from test_score_percussion import hit_input


def _reading(note_id, beat, midi, confidence, seconds):
    return {"id": note_id, "midiNote": midi, "quantizedBeat": beat, "quantizedEndBeat": beat + 0.5,
            "confidence": confidence, "sourceKind": "mix_chords", "tab": None,
            "startSeconds": 1.0, "endSeconds": 1.0 + seconds}


def test_only_faint_short_notes_on_a_drum_slot_count_as_drum_sound() -> None:
    slots = frozenset({2.0})
    assert likely_drum_sound(_reading("kick", 2.0, 32, 0.32, 0.13), slots)
    assert not likely_drum_sound(_reading("held", 2.0, 32, 0.32, 0.5), slots)      # rings too long
    assert not likely_drum_sound(_reading("sure", 2.0, 32, 0.6, 0.13), slots)      # confident
    assert not likely_drum_sound(_reading("offbeat", 2.5, 32, 0.32, 0.13), slots)  # no drum there
    assert not likely_drum_sound(_reading("kick", 2.0, 32, 0.32, 0.13), frozenset())
    assert not likely_drum_sound({**_reading("x", 2.0, 32, 0.32, 0.13), "startSeconds": None}, slots)


def test_the_reduction_counts_drum_sounds_among_the_notes_it_leaves_out() -> None:
    notes = [
        _reading("c", 0.0, 60, 0.8, 0.5), _reading("e", 0.0, 64, 0.8, 0.5),
        _reading("cymbal", 0.0, 92, 0.33, 0.14), _reading("kick", 0.0, 32, 0.32, 0.12),
    ]
    reduced, left_out = reading_reduction(notes, drum_slots=frozenset({0.0}))
    assert sorted(note["id"] for note in reduced) == ["c", "e"] and left_out == 2
    unchanged, none_left = reading_reduction(notes)
    assert len(unchanged) == 4 and none_left == 0
    # Fretted parts keep every fingered note, drum slots or not.
    everything, kept = reading_reduction(notes, split_staves=False, max_per_chord=None, drum_slots={0.0})
    assert len(everything) == 4 and kept == 0


def test_notation_leaves_the_drum_sound_out_but_midi_keeps_it() -> None:
    events = [
        _note("c", 0.0, 1.0, 60, source_kind="mix_chords"),
        _note("e", 0.0, 1.0, 64, source_kind="mix_chords"),
        _note("cymbal", 0.5, 0.64, 92, 0.33, source_kind="mix_chords"),
    ]
    hits = [hit_input("h1", "cymbal_like", 0.5)]
    document = build_score_document(events, tempo_bpm=120.0, percussion_hits=hits)
    for measure in document["measures"]:
        for note in measure["notes"]:
            note["tab"] = None
    document["scoreParts"] = plan_score_parts([n for m in document["measures"] for n in m["notes"]])
    assert any(hit["quantizedBeat"] == 1.0 for m in document["measures"] for hit in m["percussionHits"])
    root = ET.fromstring(score_to_musicxml_text(document))
    pitched = [
        (n.findtext("pitch/step"), n.findtext("pitch/octave"))
        for n in root.find("part").iter("note") if n.find("pitch") is not None
    ]
    assert ("G", "6") not in pitched and ("C", "4") in pitched
    midi = read_midi(score_to_midi_bytes(document))
    notes_on = [d for track in midi.tracks for _t, status, d in track.channel if status & 0xF0 == 0x90]
    assert any(data[0] == 92 for data in notes_on)
