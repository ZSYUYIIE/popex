"""A song that moves to another key gets a new key signature there (Cycle 116)."""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.key_changes import find_key_parts, signature_by_bar, signature_keys, signature_words
from app.score_artifacts import ScoreArtifactValidationError, _validate_tonality, validate_score_artifact
from app.score_construction import (
    SCORE_SCHEMA_VERSION,
    ScoreConstructionError,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from app.score_pipeline import score_export_document
from app.spelling import spell_document
from app.tonal_context import build_tonal_context
from test_rhythm_grids import _saved_document
from test_score_first import card, panel
from test_short_bars import midi_events

MAJOR = (0, 2, 4, 5, 7, 9, 11)
CHORDS = {0: "C", 5: "F", 7: "G", 9: "Am"}
NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


def song(*keys: int, short: dict[int, int] | None = None):
    """Bars of a I-vi-IV-V tune, each in the major key of the given pitch class."""
    measures = []
    for index, key in enumerate(keys):
        root = (0, 9, 5, 7)[index % 4]
        steps = [step for step in range(root, root + 12) if step % 12 in MAJOR][:5]
        beats = (short or {}).get(index, 4)
        notes = [
            {"id": f"n{index}-{beat}", "midiNote": 60 + key + steps[(beat * 2) % 5], "quantizedBeat": 4.0 * index + beat,
             "quantizedEndBeat": 4.0 * index + beat + 1, "quantizedDurationBeats": 1.0, "confidence": 0.9, "sourceKind": "vocals"}
            for beat in range(beats)
        ]
        notes.append(
            {"id": f"b{index}", "midiNote": 36 + key + root, "quantizedBeat": 4.0 * index, "quantizedEndBeat": 4.0 * index + beats,
             "quantizedDurationBeats": float(beats), "confidence": 0.9, "sourceKind": "bass",
             "tab": {"instrument": "bass", "status": "unplayable", "string": None, "fret": None}}
        )
        chord = NAMES[(key + root) % 12] + ("m" if root == 9 else "")
        measures.append(
            {"measureIndex": index, "notes": notes, "chordSymbol": chord, "chordChanges": [], "harmony": [],
             "percussionHits": [], **({"beats": beats} if beats < 4 else {})}
        )
    return measures


LAST_CHORUS_UP = [0] * 24 + [1] * 12


def document_of(measures):
    tonality = build_tonal_context(measures)
    measures = spell_document({"measures": measures, "tonality": tonality, "timing": {"beatsPerMeasure": 4}})["measures"]
    return {
        "schemaVersion": SCORE_SCHEMA_VERSION, "tempoBpm": 100.0, "beatsPerMeasure": 4, "divisions": 480,
        "measureCount": len(measures), "measures": measures, "keySignature": tonality["keySignature"],
        "keyChanges": tonality["keyChanges"],
    }


# -- finding ---------------------------------------------------------------------


def test_the_last_chorus_a_semitone_up_is_a_new_part() -> None:
    assert find_key_parts(song(*LAST_CHORUS_UP)) == [(0, 0), (24, 1)]


@pytest.mark.parametrize("up", range(1, 12))
def test_every_new_key_is_found(up: int) -> None:
    # Keys a fifth apart differ in one note, so it takes longer to be sure of them.
    bars = 48 if up in (5, 7) else 20
    [(first, home), (start, there)] = find_key_parts(song(*[3] * bars, *[(3 + up) % 12] * bars))
    assert (first, home, there) == (0, 3, (3 + up) % 12) and abs(start - bars) <= 1


def test_there_and_back_again() -> None:
    assert find_key_parts(song(*[7] * 16, *[4] * 16, *[7] * 16)) == [(0, 7), (16, 4), (32, 7)]


@pytest.mark.parametrize("bars", [1, 2, 4, 7])
def test_an_excursion_keeps_its_accidentals(bars: int) -> None:
    assert find_key_parts(song(*[0] * 20, *[1] * bars, *[0] * 20)) == [(0, 0)]
    assert find_key_parts(song(*[0] * 24, *[1] * bars)) == [(0, 0)]


def test_empty_and_short_music_has_no_change() -> None:
    assert find_key_parts([]) == [] and find_key_parts(song(*[0] * 7, *[1] * 8)) == []
    silent = [{**measure, "notes": []} for measure in song(*[0] * 40)]
    assert len(find_key_parts(silent)) == 1


# -- the tonal context --------------------------------------------------------------


def test_the_context_names_the_first_key_and_every_change() -> None:
    result = build_tonal_context(song(*LAST_CHORUS_UP), chroma_mean=[1.0] * 12)
    assert result["primaryCandidate"]["displayName"] == "C Ionian (major)"  # not a mixture of both keys
    # The chords of this tune do not settle its home note, so neither part names major or minor.
    assert result["keySignature"] == {"fifths": 0, "mode": "none"}
    assert result["keyChanges"] == [
        {"startMeasure": 24, "keySignature": {"fifths": -5, "mode": "none"}, "displayName": None}
    ]


def scales(key: int):
    """Sixteen bars of tunes that begin and end on the home note."""
    return [
        {"measureIndex": bar, "harmony": [], "notes": [
            *({"id": f"{key}-{bar}-{beat}", "midiNote": 60 + key + step, "quantizedBeat": 4.0 * bar + beat,
               "quantizedDurationBeats": 1.0, "confidence": 0.9, "sourceKind": "vocals"}
              for beat, step in enumerate(((0, 4, 7, 12), (0, 2, 4, 5), (7, 9, 11, 12), (12, 7, 4, 0))[bar % 4])),
            {"id": f"b{key}-{bar}", "midiNote": 36 + key + (0, 0, 7, 0)[bar % 4], "quantizedBeat": 4.0 * bar,
             "quantizedDurationBeats": 4.0, "confidence": 0.9, "sourceKind": "bass"},
        ]}
        for bar in range(16)
    ]


def test_a_part_with_a_clear_home_note_names_its_key() -> None:
    result = build_tonal_context(scales(0) + scales(1))
    assert result["keySignature"] == {"fifths": 0, "mode": "major"}
    assert result["keyChanges"] == [
        {"startMeasure": 16, "keySignature": {"fifths": -5, "mode": "major"}, "displayName": "Db Ionian (major)"}
    ]
    assert result["evidence"]["usesAnalysisChroma"] is False  # it mixes both keys
    assert build_tonal_context(song(*[0] * 36))["keyChanges"] == []


def test_the_signature_in_force_in_every_bar() -> None:
    first, later = {"fifths": 0, "mode": "major"}, {"fifths": -5, "mode": "major"}
    assert signature_by_bar(4, first, [{"startMeasure": 2, "keySignature": later}]) == [first, first, later, later]
    assert signature_by_bar(2, None, None) == [None, None]
    assert [signature_words(fifths) for fifths in (0, 1, 3, -1, -5)] == [
        "no sharps or flats", "1 sharp", "3 sharps", "1 flat", "5 flats",
    ]
    assert [signature_keys(fifths) for fifths in (-7, 0, 5)] == ["Cb major or Ab minor", "C major or A minor", "B major or G# minor"]


# -- the files -------------------------------------------------------------------------


def keys_of(part: ET.Element) -> list[tuple[str, str]]:
    return [
        (measure.get("number"), measure.findtext("attributes/key/fifths"))
        for measure in part.findall("measure") if measure.find("attributes/key") is not None
    ]


def test_musicxml_changes_the_signature_and_needs_no_accidentals_there() -> None:
    root = ET.fromstring(score_to_musicxml_text(document_of(song(*LAST_CHORUS_UP))))
    assert [keys_of(part) for part in root.findall("part")] == [[("1", "0"), ("25", "-5")]] * 2  # melody, bass with TAB
    assert not list(root.iter("accidental"))
    # The TAB lines get no key signature of their own.
    melody, bass = (part.findall("measure")[24].find("attributes/key") for part in root.findall("part"))
    assert melody.get("number") is None and bass.get("number") == "1"
    steps = {
        (note.findtext("pitch/step"), note.findtext("pitch/alter"))
        for measure in root.find("part").findall("measure")[24:] for note in measure.findall("note") if note.find("pitch") is not None
    }
    assert ("D", "-1") in steps and ("C", "1") not in steps  # D flat, not C sharp
    chords = [harmony.findtext("root/root-step") for harmony in root.iter("harmony")]
    assert chords[24:28] == ["D", "B", "G", "A"]


def test_one_bar_can_change_key_and_time_signature() -> None:
    document = document_of(song(*LAST_CHORUS_UP, short={23: 2}))
    root = ET.fromstring(score_to_musicxml_text(document))
    measure = root.find("part").findall("measure")[24]
    assert [child.tag for child in measure.find("attributes")] == ["key", "time"]
    signatures = [(tick / 480, kind, data) for _track, tick, kind, data in midi_events(score_to_midi_bytes(document)) if kind in (0x58, 0x59)]
    assert [(beat, data[0]) for beat, kind, data in signatures if kind == 0x58] == [(0, 4), (92, 2), (94, 4)]
    assert [(beat, data) for beat, kind, data in signatures if kind == 0x59] == [(0, b"\x00\x00"), (94, b"\xfb\x00")]


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_a_key_change_validates_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    xml = score_to_musicxml_text(document_of(song(*LAST_CHORUS_UP, short={23: 2})))
    assert schema.validate(etree.fromstring(xml.encode("utf-8"))), schema.error_log


@pytest.mark.parametrize(
    "changes",
    [
        "x", [1], [{"startMeasure": 0, "keySignature": {"fifths": 1, "mode": "major"}}],
        [{"startMeasure": 99, "keySignature": {"fifths": 1, "mode": "major"}}],
        [{"startMeasure": 5, "keySignature": None}],
        [{"startMeasure": 5, "keySignature": {"fifths": 1, "mode": "major"}}] * 2,
    ],
)
def test_changes_that_cannot_be_are_refused(changes) -> None:
    document = {**document_of(song(*[0] * 20)), "keyChanges": changes}
    for export in (score_to_midi_bytes, score_to_musicxml_text):
        with pytest.raises(ScoreConstructionError):
            export(document)


# -- the saved score -------------------------------------------------------------------------


def test_names_follow_the_key_of_their_bar() -> None:
    measures = song(*LAST_CHORUS_UP)
    measures[2]["chordSymbol"] = measures[26]["chordSymbol"] = "C#"
    spelled = spell_document({"measures": measures, "tonality": build_tonal_context(measures), "timing": {"beatsPerMeasure": 4}})
    assert spelled["measures"][26]["chordSymbol"] == "Db"
    assert all("#" not in note["noteName"] for measure in spelled["measures"][24:] for note in measure["notes"])


def test_saved_scores_hold_key_changes_from_schema_24(tmp_path: Path) -> None:
    _settings, _job_id, document = _saved_document(tmp_path)
    assert document["schemaVersion"] == 24
    assert document["tonality"]["keyChanges"] == [] and "keyChanges" not in score_export_document(document)
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact({**document, "schemaVersion": 23})

    tonality = build_tonal_context(scales(0) + scales(1))
    [change] = tonality["keyChanges"]
    _validate_tonality(tonality, 32, 24)
    assert score_export_document({**document, "tonality": tonality})["keyChanges"] == [change]
    signature = change["keySignature"]
    for bad in (
        [{**change, "startMeasure": 0}], [{**change, "startMeasure": 32}], [change, change],
        [{**change, "keySignature": tonality["keySignature"]}], [{**change, "keySignature": {**signature, "fifths": 9}}],
        [{**change, "keySignature": {**signature, "mode": "loud"}}], [{**change, "displayName": 3}], [{"startMeasure": 4}], None,
    ):
        with pytest.raises(ScoreArtifactValidationError):
            _validate_tonality({**tonality, "keyChanges": bad}, 32, 24)


def test_the_page_says_where_the_key_changes() -> None:
    def shown(changes):
        tonality = {"primaryCandidate": {"displayName": "C Ionian (major)", "confidence": 0.8},
                    "keySignature": {"fifths": 0, "mode": "major"}, "keyChanges": changes}
        return card(detail={"tonality": tonality})

    up = {"startMeasure": 24, "keySignature": {"fifths": -5, "mode": "major"}, "displayName": "Db Ionian (major)"}
    one = shown([up])
    assert "<span>80% sure, changes in bar 25</span>" in panel(one)
    assert "Key signature: no sharps or flats, from bar 25 5 flats" in one and "(Db Ionian (major))" in one
    assert "changes 2 times" in panel(shown([up, {**up, "startMeasure": 30}]))
    none = shown([])
    assert "changes" not in panel(none) and "Key signature:" not in none


def test_a_guessed_home_note_is_not_named_as_the_key() -> None:
    def fact(confidence, signature, changes=()):
        tonality = {"primaryCandidate": {"displayName": "E Lydian", "confidence": confidence}, "keySignature": signature, "keyChanges": list(changes)}
        return re.findall(r"<dt>Key</dt><dd>([^<]+?)(?: <span>([^<]+)</span>)?</dd>", panel(card(detail={"tonality": tonality})))[0]

    five_sharps = {"fifths": 5, "mode": "none"}
    assert fact(0.02, five_sharps) == ("5 sharps", "B major or G# minor")
    up = {"startMeasure": 64, "keySignature": {"fifths": 0, "mode": "none"}, "displayName": None}
    assert fact(0.02, five_sharps, [up]) == ("5 sharps", "B major or G# minor, changes in bar 65")
    assert fact(0.4, {"fifths": -7, "mode": "none"}) == ("7 flats", "Cb major or Ab minor")
    assert fact(0.3, None) == ("Not named", "No key is clear enough")
    assert fact(0.5, five_sharps) == ("E Lydian", "50% sure")
