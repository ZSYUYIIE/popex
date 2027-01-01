"""Chord names as musicians type them reach MusicXML as chords, not as words."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET

import pytest

from app.chord_names import read_kind
from app.score_construction import build_score_document, parse_chord_symbol, score_to_musicxml_text
from app.score_corrections import new_operation
from app.spelling import move_symbol
from app.version_keys import sounding


@pytest.mark.parametrize("suffix, kind, degrees", [
    ("7#9", "dominant", "add+1 9"), ("7(b9, #11)", "dominant", "add-1 9, add+1 11"), ("7♭9♭13", "dominant", "add-1 9, add-1 13"),
    ("7#5", "dominant", "alter+1 5"), ("7alt", "dominant", "alter+1 5, add-1 9, add+1 9"), ("13#11", "dominant-13th", "alter+1 11"),
    ("13b9", "dominant-13th", "alter-1 9"), ("maj7#11", "major-seventh", "add+1 11"), ("maj13", "major-13th", ""), ("Δ9", "major-ninth", ""),
    ("∆7", "major-seventh", ""), ("ma7", "major-seventh", ""), ("m11", "minor-11th", ""), ("m7(b5)", "half-diminished", ""),
    ("-7b5", "half-diminished", ""), ("m9b5", "minor-ninth", "alter-1 5"), ("m(maj9)", "major-minor", "add+0 9"), ("mM7", "major-minor", ""),
    ("6/9", "major-sixth", "add+0 9"), ("m69", "minor-sixth", "add+0 9"), ("add9", "major", "add+0 9"), ("2", "major", "add+0 2"),
    ("madd9", "minor", "add+0 9"), ("m(add11)", "minor", "add+0 11"), ("7sus4", "suspended-fourth", "add+0 7"), ("7sus", "suspended-fourth", "add+0 7"),
    ("9sus4", "suspended-fourth", "add+0 7, add+0 9"), ("maj7sus4", "suspended-fourth", "add+1 7"), ("7sus4b9", "suspended-fourth", "add+0 7, add-1 9"),
    ("sus2sus4", "suspended-fourth", "add+0 2"), ("(no3)", "major", "subtract+0 3"), ("5add9", "power", "add+0 9"), ("7(13)", "dominant", "add+0 13"),
])
def test_names_are_read_in_full(suffix: str, kind: str, degrees: str) -> None:
    found, more = read_kind(suffix)
    assert found == kind and ", ".join(f"{item.type}{item.alter:+d} {item.value}" for item in more) == degrees


@pytest.mark.parametrize("suffix", [
    "7()", "7((#9)", "7(#9", "7,,", "7#9#9", "713", "(9)", "+9", "m7sus4", "6sus4", "foo", "7b9x", "77", "m5", "9add9", "7 ad lib", "sus4sus2", "maj7alt",
])
def test_names_that_are_not_clear_stay_words(suffix: str) -> None:
    assert read_kind(suffix) is None and parse_chord_symbol(f"C{suffix}") is None


def _document(symbols: list[str]) -> dict:
    notes = [{"id": f"n{bar}", "startSeconds": 2.0 * bar, "endSeconds": 2.0 * bar + 0.4, "midiNote": 60, "confidence": 0.9} for bar in range(len(symbols))]
    document = build_score_document(notes, tempo_bpm=120.0)
    for measure, symbol in zip(document["measures"], symbols):
        measure["chordSymbol"] = symbol
    return document


def test_the_file_says_the_kind_the_degrees_and_the_name() -> None:
    root = ET.fromstring(score_to_musicxml_text(_document(["F#7(b9,#11)/A#", "Gadd9", "D6/9", "C7 ad lib"])))
    altered, added, sixth = root.findall(".//harmony")
    assert altered.find("kind").text == "dominant" and altered.find("kind").get("text") == "7(b9,#11)"
    assert [(item.findtext("degree-value"), item.findtext("degree-alter"), item.findtext("degree-type"), item.get("print-object")) for item in altered.iter("degree")] == [
        ("9", "-1", "add", "no"), ("11", "1", "add", "no"),
    ]
    assert altered.findtext("bass/bass-step") == "A" and [child.tag for child in altered] == ["root", "kind", "bass", "degree", "degree"]
    assert added.findtext("degree/degree-value") == "9" and sixth.find("kind").get("text") == "6/9"
    assert [words.text for words in root.iter("words")] == ["C7 ad lib"]


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="needs POPEX_MUSICXML_XSD and lxml")
def test_degrees_validate_against_musicxml_schema() -> None:
    etree = pytest.importorskip("lxml.etree")
    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    text = score_to_musicxml_text(_document(["F#7(b9,#11)/A#", "Am(maj9)", "C7sus4", "E7alt", "C(no3)"]))
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_names_move_with_the_key_and_are_told_apart() -> None:
    assert move_symbol("C6/9/G", 2) == "D6/9/A" and move_symbol("C7(b9,#11)/E", -3) == "Eb7(b9,#11)/G"
    assert sounding("C7#9") != sounding("C7") and sounding("C#7#9") == sounding("Db7(#9)") == sounding("C7#9", 1)
    for symbol in ("CΔ7", "C△7", "C∆7"):
        assert new_operation({"op": "set_chord", "target": {"measureIndex": 0}, "symbol": symbol})["symbol"] == symbol


def test_printed_flats_and_sharps_are_kept_as_typed_ones() -> None:
    """A chord copied with B♭ in it moves with the key like one typed as Bb."""
    chord = new_operation({"op": "set_chord", "target": {"measureIndex": 0}, "symbol": "B♭13(♯11)/A♭"})["symbol"]
    assert chord == "Bb13(#11)/Ab" and move_symbol(chord, 3) == "G13(#11)/F"
    changes = [{"beat": 0.0, "symbol": "E♭7"}, {"beat": 2.0, "symbol": "Eb7"}, {"beat": 3.0, "symbol": "F♯m7♭5"}]
    saved = new_operation({"op": "set_bar_chords", "target": {"measureIndex": 0}, "chords": changes})["chords"]
    assert saved == [{"beat": 0.0, "symbol": "Eb7"}, {"beat": 3.0, "symbol": "F#m7b5"}]
