"""Thirty-second notes, written by a musician (Cycle 430)."""

from __future__ import annotations

import os
from xml.etree import ElementTree

import pytest

from app.score_artifacts import validate_score_artifact
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import CorrectionError, apply_corrections, correction_step, new_operation, validate_operation
from app.score_pipeline import score_export_document
from test_old_drafts import _draft
from test_write_triplets import _page, emptied, written

RUN = [(index / 8, 1 / 8) for index in range(8)]


def _bar(places: list[tuple[float, float]], version: int = 27) -> dict:
    draft = _draft(version)
    gone, line = emptied(draft)
    corrected, report = apply_corrections(draft, gone + [written(line, beat, length) for beat, length in places])
    assert not report["notApplicable"]
    validate_score_artifact(corrected)
    return corrected


def _notes(document: dict) -> list[ElementTree.Element]:
    bar = next(ElementTree.fromstring(score_to_musicxml_text(score_export_document(document))).iter("part")).find("measure")
    return [note for note in bar.iter("note") if note.findtext("staff", "1") == "1"]


@pytest.mark.parametrize("version", (12, 27))
def test_a_run_of_eight_has_three_beams(version: int) -> None:
    notes = [note for note in _notes(_bar(RUN, version)) if note.find("pitch") is not None]
    assert [(note.findtext("type"), note.findtext("duration")) for note in notes] == [("32nd", "60")] * 8
    assert [len(note.findall("beam")) for note in notes] == [3] * 8
    assert not any(note.find("time-modification") is not None for note in notes)


def test_every_mix_of_places_has_written_values() -> None:
    for places in ([(0, 3 / 8), (3 / 8, 1 / 8), (0.5, 0.5)], [(0, 7 / 8), (7 / 8, 1 / 8)], [(1 / 8, 1 / 8)], [(0.125, 0.5), (1.5, 0.125)],
                   [(0, 1 / 8), (1 / 8, 5 / 24), (1 / 3, 1 / 3)], [(3.875, 0.25)]):
        corrected = _bar(places)
        for note in _notes(corrected):
            assert note.findtext("type") or note.find("rest[@measure]") is not None, places
        assert score_to_midi_bytes(score_export_document(corrected)).startswith(b"MThd")


def test_a_note_after_a_thirty_second_shows_the_next_sixteenth() -> None:
    notes = [note for note in _notes(_bar([(1 / 8, 7 / 8)])) if note.find("pitch") is not None]
    assert [(note.findtext("type"), len(note.findall("dot"))) for note in notes] == [("32nd", 0), ("eighth", 1)]
    assert [tie.get("type") for note in notes for tie in note.findall("tie")] == ["start", "stop"]


def test_places_between_the_steps_are_refused() -> None:
    target = {"noteId": "n"}
    for beat, length in ((1 / 16, 1), (0, 1 / 12), (5 / 24, 1), (0, 1 / 24)):
        with pytest.raises(CorrectionError):
            validate_operation({"op": "set_note_timing", "target": target, "measureIndex": 0, "beat": beat, "durationBeats": length})
    draft = _draft(27)
    _gone, line = emptied(draft)
    _corrected, report = apply_corrections(draft, [written(line, 1 / 8, 1 / 3)])
    assert "between two steps" in report["notApplicable"][0]["reason"]


def test_a_drum_fill_in_thirty_seconds() -> None:
    draft = _draft(27)
    hits = [{"beat": index / 8, "broadVoice": "mid_drum"} for index in range(8)]
    corrected, report = apply_corrections(draft, correction_step([{"op": "set_bar_drums", "target": {"measureIndex": 0}, "hits": hits}]))
    assert report["applied"]
    validate_score_artifact(corrected)
    root = ElementTree.fromstring(score_to_musicxml_text(score_export_document(corrected)))
    drums = [note for note in root.iter("note") if note.find("unpitched") is not None][:8]
    assert [note.findtext("type") for note in drums] == ["32nd"] * 8


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_thirty_seconds_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    for places in (RUN, [(0, 1 / 8), (1 / 8, 5 / 24), (1 / 3, 1 / 3)]):
        text = score_to_musicxml_text(score_export_document(_bar(places)))
        assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_the_page_moves_grows_and_reads_thirty_seconds() -> None:
    result = _page("""
const go=(id,change)=>R.rollOperation(three,at(id).note,change)?.operation??null;
R.setSteps("s","eighth");const fine={later:go("b","later"),shorter:go("a","shorter"),last:go("i","later")};
const small={...at("b").note,quantizedBeat:1/8,quantizedEndBeat:.25,quantizedDurationBeats:1/8};
const none=R.rollOperation(three,small,"shorter");R.setSteps("s","quarter");
console.log(JSON.stringify({fine,none,coarse:R.rollOperation(three,small,"later").operation,typed:[1.13,1.125,.38,1.33,.67,1.5].map(R.typedBeat),after:R.noteEnd(three,small),panel:R.renderRollPanel(job,three)}));
""")
    assert (result["fine"]["later"]["beat"], result["fine"]["later"]["durationBeats"]) == (3 / 8, 1 / 4)
    assert result["fine"]["shorter"]["durationBeats"] == 1 / 8 and result["none"] is None
    assert result["fine"]["last"]["beat"] == 3 + 3 / 8
    # In steps of sixteenths a thirty-second goes to the next of them and keeps its length.
    assert (result["coarse"]["beat"], result["coarse"]["durationBeats"]) == (1 / 4, 1 / 8)
    assert result["typed"] == [1.125, 1.125, 0.375, 4 / 3, 2 / 3, 1.5] and result["after"] == {"measureIndex": 0, "beat": 0.25}
    for operation in (result["coarse"], *result["fine"].values()):
        assert validate_operation(operation)
