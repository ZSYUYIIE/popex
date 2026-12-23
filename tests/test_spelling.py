"""Chords and notes are named the way musicians write them in the key (Cycle 109)."""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.score_construction import build_score_document, score_to_midi_bytes, score_to_musicxml_text
from app.spelling import note_name, note_spelling, respell_symbol, spell_document, spelling_key
from test_harmony_api import make_settings
from test_score_corrections import add, build, client_for, saved, stored_document
from test_score_percussion import create_drum_job


def major(fifths: int) -> dict:
    return {"fifths": fifths, "mode": "major"}


def minor(fifths: int) -> dict:
    return {"fifths": fifths, "mode": "minor"}


@pytest.mark.parametrize(
    ("key", "typed", "written"),
    [
        (major(0), "A# D# G# F#dim C#dim7", "Bb Eb Ab F#dim C#dim7"),  # C: borrowed chords, passing chords
        (major(1), "A# D# F C#dim", "Bb Eb F C#dim"),  # G
        (major(4), "Ebm Abm C G D", "D#m G#m C G D"),  # E
        (major(-3), "A#7 G# C#", "Bb7 Ab Db"),  # E flat
        (minor(0), "A# E7 G#dim D#dim", "Bb E7 G#dim D#dim"),  # A minor: lowered second, leading-note chord
        (minor(-3), "G# A# F#dim C#", "Ab Bb F#dim Db"),  # C minor
    ],
)
def test_chords_take_the_name_players_expect(key: dict, typed: str, written: str) -> None:
    assert " ".join(respell_symbol(symbol, key) for symbol in typed.split()) == written


def test_slash_chords_and_qualities_follow_the_root() -> None:
    key = major(0)
    assert respell_symbol("A#maj7/D", key) == "Bbmaj7/D"
    assert respell_symbol("D#/A#", key) == "Eb/Bb"
    assert respell_symbol("A7/Db", key) == "A7/C#"  # the third of A
    assert respell_symbol("Fm/G#", key) == "Fm/Ab"
    assert respell_symbol("E/Ab", key) == "E/G#"
    for text in ("N.C.", "tacet", ""):
        assert respell_symbol(text, key) == text


def test_notes_follow_the_key_then_the_chord_then_the_nearest_name() -> None:
    def name(midi: int, key: dict, root: int | None = None, quality: str = "") -> str:
        return note_name(midi, note_spelling(midi, key, None if root is None else (root, quality)))

    assert name(70, major(0)) == "Bb4" and name(66, major(0)) == "F#4"
    assert name(61, major(0), 3, "7") == "C#4"  # A7
    assert name(68, major(0), -1, "m") == "Ab4"  # F minor
    assert name(68, major(0), 4, "7") == "G#4"  # E7
    assert name(66, major(0), 0, "dim") == "Gb4"  # the lowered fifth of C dim
    assert name(63, minor(1), 5, "7") == "D#4"  # B7 in E minor
    assert name(70, major(3)) == "A#4" and name(60, major(-3)) == "C4"
    assert name(65, major(4), 7, "") == "E#4"  # C sharp major in E: its third
    assert name(65, major(4)) == "F4"  # no E sharp without a chord that asks for it


def test_a_written_step_keeps_its_own_octave() -> None:
    assert note_name(60, ("B", 1)) == "B#3" and note_name(59, ("C", -1)) == "Cb4"


def _document(notes: list[tuple[float, float, int]], chords: list[str | None], key: dict | None = None) -> dict:
    events = [
        {"id": f"n{index}", "startSeconds": start * 0.5, "endSeconds": end * 0.5 - 0.01, "midiNote": midi, "confidence": 0.9}
        for index, (start, end, midi) in enumerate(notes)
    ]
    document = build_score_document(events, tempo_bpm=120.0)
    document["keySignature"] = key
    for measure, chord in zip(document["measures"], chords):
        measure["chordSymbol"] = chord
    return document


def _written(document: dict) -> list[tuple[str, str | None, str | None]]:
    root = ET.fromstring(score_to_musicxml_text(document))
    return [
        (f"{n.findtext('pitch/step')}{n.findtext('pitch/octave')}", n.findtext("pitch/alter"), n.findtext("accidental"))
        for n in root.iter("note")
        if n.find("pitch") is not None
    ]


def test_a_sign_is_written_once_a_bar_and_a_return_gets_a_natural() -> None:
    line = [(0, 1, 70), (1, 2, 70), (2, 3, 69), (3, 4, 71), (4, 5, 70), (5, 6, 58)]
    assert _written(_document(line, ["Bb", None], major(0))) == [
        ("B4", "-1", "flat"), ("B4", "-1", None), ("A4", None, None), ("B4", None, "natural"),
        ("B4", "-1", "flat"),  # a new bar starts afresh
        ("B3", "-1", "flat"),  # and another octave has its own sign
    ]


def test_a_note_tied_over_the_bar_line_needs_no_new_sign_but_the_next_one_does() -> None:
    written = _written(_document([(3, 5, 70), (5, 6, 70), (6, 7, 71)], [None, None], major(0)))
    assert written == [
        ("B4", "-1", "flat"), ("B4", "-1", None), ("B4", "-1", "flat"), ("B4", None, "natural"),
    ]


def test_without_a_signature_the_notes_say_which_names_to_use() -> None:
    in_e = [(i, i + 1, midi) for i, midi in enumerate((64, 66, 68, 69, 71, 73, 75, 76, 64, 68, 71, 73))]
    document = _document(in_e, ["C#m", None, None])
    assert spelling_key(document["measures"], None)["fifths"] in (3, 4, 5)
    assert respell_symbol("Dbm", spelling_key(document["measures"], None)) == "C#m"
    assert all(alter != "-1" for _step, alter, _sign in _written(document))


def test_respelling_moves_no_pitch() -> None:
    document = _document([(i / 2, i / 2 + 0.5, 48 + i) for i in range(24)], ["A#7", "E", "G#m"], minor(-3))
    respelled = copy.deepcopy(document)
    respelled["measures"][0]["chordSymbol"] = "Bb7"
    assert score_to_midi_bytes(document) == score_to_midi_bytes(respelled)
    steps = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    sounding = [
        12 * (int(name[1]) + 1) + steps[name[0]] + int(alter or 0) for name, alter, _sign in _written(document)
    ]
    assert sorted(set(sounding)) == list(range(48, 72))


def test_saved_scores_are_shown_and_exported_with_these_names(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        raw = stored_document(settings, job_id)
        shown = saved(client, job_id)
        key = spelling_key(raw["measures"], (raw["tonality"] or {}).get("keySignature"))
        for before, after in zip(raw["measures"], shown["measures"]):
            assert [note["midiNote"] for note in before["notes"]] == [note["midiNote"] for note in after["notes"]]
            if before["chordSymbol"]:
                assert after["chordSymbol"] == respell_symbol(before["chordSymbol"], key)
        # A chord the musician types keeps its spelling, and what it replaced is named as in the original view.
        response = add(client, job_id, 0, {"op": "set_chord", "target": {"measureIndex": 0}, "symbol": "A#7"})
        assert response.status_code == 200, response.text
        corrected = saved(client, job_id)
        assert corrected["measures"][0]["chordSymbol"] == "A#7"
        original = saved(client, job_id, "original")
        assert corrected["corrections"]["review"]["chords"]["0"] == original["measures"][0]["chordSymbol"]
        xml = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text
        assert "<root-step>A</root-step><root-alter>1</root-alter>" in xml
        assert stored_document(settings, job_id) == raw  # the saved prediction is untouched


def test_spelling_a_document_leaves_the_original_alone() -> None:
    document = {
        "timing": {"beatsPerMeasure": 4}, "tonality": {"keySignature": major(0)},
        "measures": [{
            "measureIndex": 0, "chordSymbol": None, "chordChanges": [{"beat": 0.0, "symbol": "A7"}, {"beat": 2.0, "symbol": "A#"}],
            "harmony": [{"symbol": "A#", "confidence": 0.9}, {"symbol": None}],
            "notes": [
                {"id": "a", "midiNote": 61, "noteName": "C#4", "quantizedBeat": 0.0},
                {"id": "b", "midiNote": 58, "noteName": "A#3", "quantizedBeat": 2.0},
            ],
        }],
    }
    before = copy.deepcopy(document)
    spelled = spell_document(document)
    assert document == before
    bar = spelled["measures"][0]
    assert [change["symbol"] for change in bar["chordChanges"]] == ["A7", "Bb"]
    assert [note["noteName"] for note in bar["notes"]] == ["C#4", "Bb3"]
    assert [item["symbol"] for item in bar["harmony"]] == ["Bb", None]
    kept = spell_document(document, typed_chords={0})["measures"][0]
    assert kept["chordChanges"][1]["symbol"] == "A#"
