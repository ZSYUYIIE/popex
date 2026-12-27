"""Every staff has something to read (Cycle 318). Until then tablature and drums stood below an empty staff."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET

import pytest

from app.score_construction import build_score_document, score_to_musicxml_text
from test_chord_shapes import _chord_document, _words
from test_score_percussion import hit_input


def _names(root: ET.Element) -> list[str]:
    return [item.text for item in root.iter("part-name")]


def _tabbed(instrument: str = "guitar", *, drums: bool = False) -> dict:
    document = {**_chord_document(guitar=True), "scoreParts": []}  # every note is in the tablature
    if instrument == "bass":
        for measure in document["measures"]:
            for note in measure["notes"]:
                note.update(midiNote=note["midiNote"] - 24, tab={"instrument": "bass", "status": "out_of_range", "string": None, "fret": None})
        document["tablature"] = None
    if drums:
        document["measures"][0]["percussionHits"] = _drums(0)["measures"][0]["percussionHits"]
    return document


def _drums(chords: int = 1) -> dict:
    document = build_score_document(
        [], tempo_bpm=120.0, percussion_hits=[hit_input(f"h{beat}", "low_drum", beat / 2) for beat in range(8)],
    )
    document["scoreParts"] = []
    if chords:
        document["measures"][0]["chordSymbol"] = "Am"
    return document


@pytest.mark.parametrize("instrument", ["guitar", "bass"])
def test_tempo_and_chords_stand_above_the_tablature(instrument) -> None:
    root = ET.fromstring(score_to_musicxml_text(_tabbed(instrument, drums=True)))
    assert len(_names(root)) == 2 and _names(root)[1] == "Drum kit"
    first, drums = root.findall("part")
    assert len(list(first.iter("metronome"))) == 1 and list(drums.iter("metronome")) == []
    assert [item.findtext("root/root-step") for item in first.iter("harmony")] == ["D", "B"] and list(drums.iter("harmony")) == []
    assert [note for note in first.iter("note") if note.find("pitch") is not None]


def test_the_capo_is_named_once_and_says_whose_it_is() -> None:
    guitar = ET.fromstring(score_to_musicxml_text(_tabbed()))
    assert _words(guitar) == ["Capo 2, chord shapes in brackets", "(C)", "(Am)", "Dadd99"]
    # Without a guitar part its shapes stand by the chords, here on the part of a bass that has no capo.
    bass = ET.fromstring(score_to_musicxml_text(_tabbed("bass")))
    assert _words(bass) == ["Guitar: Capo 2, chord shapes in brackets", "(C)", "(Am)", "Dadd99"]


def test_drums_get_a_staff_for_chords_and_only_for_chords() -> None:
    with_chords = ET.fromstring(score_to_musicxml_text(_drums()))
    assert _names(with_chords) == ["Chords", "Drum kit"]
    chords, drums = with_chords.findall("part")
    assert len(list(chords.iter("harmony"))) == 1 and list(drums.iter("harmony")) == []
    alone = ET.fromstring(score_to_musicxml_text(_drums(0)))
    assert _names(alone) == ["Drum kit"] and len(list(alone.iter("metronome"))) == 1


def test_a_score_without_any_note_is_still_a_score() -> None:
    document = {**build_score_document([], tempo_bpm=100.0), "scoreParts": []}
    assert _names(ET.fromstring(score_to_musicxml_text(document))) == ["Pitched lines"]


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="needs the MusicXML 3.1 schema")
def test_scores_without_an_empty_staff_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    for document in (_tabbed(), _tabbed("bass", drums=True), _tabbed(drums=True), _drums(), _drums(0)):
        assert schema.validate(etree.fromstring(score_to_musicxml_text(document).encode("utf-8"))), schema.error_log
