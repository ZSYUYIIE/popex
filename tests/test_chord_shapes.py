"""Chord shapes for a chosen guitar capo (Cycle 79)."""

from __future__ import annotations

import copy
import itertools
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.chord_shapes import capo_shapes, chord_shapes, has_shape_chords, shape_semitones, shapes_at
from app.score_construction import parse_chord_symbol, score_to_midi_bytes, score_to_musicxml_text
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_score_corrections import EDIT_DETAIL, EDIT_JOB
from test_score_tablature import build, client_for, create_stem_job
from test_tab_capo import _capo_document

_XSD = os.environ.get("POPEX_MUSICXML_XSD")
_PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def test_a_capo_can_help_with_written_changes_but_not_with_unprinted_alternatives() -> None:
    assert has_shape_chords([{"chordSymbol": None, "chordChanges": [{"beat": 0, "symbol": "G"}, {"beat": 2, "symbol": "Cadd9"}]}])
    assert has_shape_chords([{"chordSymbol": "Eb"}])
    assert not has_shape_chords([{}, {"chordSymbol": "N.C.", "doubtfulChords": [{"others": ["G"]}]}])


def test_the_song_keeps_its_spelling_in_the_shape_key() -> None:
    assert chord_shapes(["Eb", "Bb", "Cm", "Ab"], 3, key_fifths=-3) == {"Eb": "C", "Bb": "G", "Cm": "Am", "Ab": "F"}
    assert chord_shapes(["F#", "C#", "D#m", "B"], 2, key_fifths=6) == {"F#": "E", "C#": "B", "D#m": "C#m", "B": "A"}
    # A borrowed flat seventh stays one: Bb in C is G in A, not an unrelated spelling.
    assert chord_shapes(["C", "Bb"], 3, key_fifths=0) == {"C": "A", "Bb": "G"}
    # Without a key signature the chords stand in for it.
    assert chord_shapes(["Eb", "Bb", "Cm", "Ab"], 3) == {"Eb": "C", "Bb": "G", "Cm": "Am", "Ab": "F"}


def test_qualities_and_slash_basses_are_kept_and_unknown_text_gets_no_shape() -> None:
    symbols = ["Bbm7", "Ebsus4", "Ab/C", "N.C.", "Dadd99", "Bridge", "A verse", "<b>"]
    assert chord_shapes(symbols, 1, key_fifths=-4) == {"Bbm7": "Am7", "Ebsus4": "Dsus4", "Ab/C": "G/B"}
    assert chord_shapes([], 3) == {} and chord_shapes(["N.C."], 3) == {}


def test_names_a_guitarist_types_get_a_shape_when_their_root_is_clear() -> None:
    symbols = ["Bbadd9", "F7sus4", "Eb6/9", "Cm(add9)", "Bbadd9/D", "Ebmaj7#11", "F7(b9)"]
    assert chord_shapes(symbols, 3, key_fifths=-2) == {
        "Bbadd9": "Gadd9", "F7sus4": "D7sus4", "Eb6/9": "C6/9", "Cm(add9)": "Am(add9)",
        "Bbadd9/D": "Gadd9/B", "Ebmaj7#11": "Cmaj7#11", "F7(b9)": "D7(b9)",
    }


def test_after_a_key_change_the_shapes_are_named_for_the_new_key() -> None:
    chords = ("Eb", "Ab", "E", "A", "Eb")
    changes = [{"startMeasure": 2, "keySignature": {"fifths": 4, "mode": "major"}}]
    shapes = capo_shapes(
        [{"chordSymbol": symbol} for symbol in chords], {"capo": {"guitar": 3}}, key_fifths=-3, key_changes=changes
    )
    assert shapes == {
        "capo": 3, "chords": {"Eb": "C", "Ab": "F"},
        "changes": [{"startMeasure": 2, "chords": {"E": "Db", "A": "Gb", "Eb": "C"}}],
    }
    assert [shapes_at(shapes, bar)[symbol] for bar, symbol in enumerate(chords)] == ["C", "F", "Db", "Gb", "C"]


def test_the_other_chords_a_doubtful_one_could_be_have_shapes_too() -> None:
    measures = [{"chordSymbol": "Eb", "doubtfulChords": [{"beat": 0.0, "others": ["Cm", "Bb"]}]}]
    assert capo_shapes(measures, {"capo": {"guitar": 3}}, key_fifths=-3)["chords"] == {"Eb": "C", "Cm": "Am", "Bb": "G"}


def test_the_notation_brackets_the_shapes_of_each_key() -> None:
    document = _chord_document(guitar=True)
    document["keyChanges"] = [{"startMeasure": 1, "keySignature": {"fifths": -3, "mode": "major"}}]
    document["measures"][1].update({"chordSymbol": "Eb", "chordChanges": None})
    alone = ET.fromstring(score_to_musicxml_text(document, only_part="guitar-tab")).find("part")
    assert _words(alone) == ["Capo 2, chord shapes in brackets", "(C)", "(Db)"]


def test_every_shape_sounds_its_chord_once_the_capo_raises_it() -> None:
    def pitch(step: str, alter: int) -> int:
        return (_PITCH[step] + alter) % 12

    roots = [step + accidental for step in "ABCDEFG" for accidental in ("", "#", "b")]
    for root, semitones, key in itertools.product(roots, range(-1, 10), [None, *range(-7, 8)]):
        symbol = f"{root}m7/{root}"
        shape = chord_shapes([symbol], semitones, key_fifths=key)[symbol]
        heard, played = parse_chord_symbol(symbol), parse_chord_symbol(shape)
        assert (pitch(played["rootStep"], played["rootAlter"]) + semitones) % 12 == pitch(
            heard["rootStep"], heard["rootAlter"]
        )
        assert played["kind"] == heard["kind"]
        assert shape.split("/")[1] not in {"E#", "B#", "Cb", "Fb"}


def test_a_lowered_guitar_counts_towards_the_shape() -> None:
    assert shape_semitones({"capo": {"guitar": 3}}) == 3
    assert shape_semitones({"capo": {"guitar": 1}, "tunings": {"guitar": "half_step_down"}}) == 0
    assert shape_semitones({"capo": {"guitar": 1}, "tunings": {"guitar": "whole_step_down"}}) == -1
    assert shape_semitones({"capo": {"guitar": 1}, "tunings": {"guitar": "drop_c"}}) == -1
    assert shape_semitones({"capo": {"guitar": 1}, "tunings": {"guitar": "drop_c_sharp"}}) == 0
    assert shape_semitones({"capo": {"guitar": 2}, "tunings": {"guitar": "drop_d", "bass": "half_step_down"}}) == 2
    assert shape_semitones({"tunings": {"guitar": "half_step_down"}}) is None
    assert shape_semitones(None) is None


def test_shapes_cover_whole_bar_symbols_and_changes_inside_a_bar() -> None:
    measures = [
        {"chordSymbol": "Eb", "chordChanges": [{"beat": 0, "symbol": "F"}]},  # the whole-bar symbol wins
        {"chordSymbol": None, "chordChanges": [{"beat": 0, "symbol": "Ab"}, {"beat": 2, "symbol": "Bb"}]},
    ]
    request = {"bass": None, "guitar": None, "capo": {"guitar": 1}}
    assert capo_shapes(measures, request, key_fifths=-3) == {
        "capo": 1, "chords": {"Eb": "D", "Ab": "G", "Bb": "A"},
    }
    assert capo_shapes(measures, {"bass": None, "guitar": None}) is None


def _chord_document(*, guitar: bool) -> dict:
    document = _capo_document()  # capo 2, a guitar TAB line over two bars
    document["keySignature"] = {"fifths": 2, "mode": "major"}
    document["measures"][0]["chordSymbol"] = "D"
    document["measures"][1].update(
        {"chordSymbol": None, "chordChanges": [{"beat": 0.0, "symbol": "Bm"}, {"beat": 1.0, "symbol": "Dadd99"}]}
    )
    if not guitar:
        for measure in document["measures"]:
            for note in measure["notes"]:
                note["tab"] = None
    return document


def _words(element: ET.Element) -> list[str]:
    return [words.text for words in element.iter("words")]


def test_the_guitar_part_brackets_each_shape_and_keeps_concert_harmony() -> None:
    document = _chord_document(guitar=True)
    # "Dadd99" is kept as the musician's exact words and gets no guessed shape.
    alone = ET.fromstring(score_to_musicxml_text(document, only_part="guitar-tab")).find("part")
    assert _words(alone) == ["Capo 2, chord shapes in brackets", "(C)", "(Am)", "Dadd99"]
    assert [h.findtext("root/root-step") for h in alone.iter("harmony")] == ["D", "B"]
    # In the full score the chord symbols stay on the first part and the shapes on the guitar's.
    chords, guitar = ET.fromstring(score_to_musicxml_text(document)).findall("part")
    assert _words(chords) == ["Dadd99"] and len(list(chords.iter("harmony"))) == 2
    assert _words(guitar) == ["Guitar: Capo 2, chord shapes in brackets", "(C)", "(Am)"]


def test_without_a_guitar_line_the_shapes_sit_with_the_chord_symbols() -> None:
    root = ET.fromstring(score_to_musicxml_text(_chord_document(guitar=False)))
    assert _words(root.find("part"))[:2] == ["Capo 2, chord shapes in brackets", "(C)"]
    plain = _chord_document(guitar=False)
    plain.pop("tabCapo")
    assert _words(ET.fromstring(score_to_musicxml_text(plain))) == ["Dadd99"]


def test_a_shape_moves_with_a_chord_change_inside_the_bar() -> None:
    document = _chord_document(guitar=True)
    document["measures"][1]["chordChanges"][1]["symbol"] = "G"
    bar = ET.fromstring(score_to_musicxml_text(document, only_part="guitar-tab")).findall("part/measure")[1]
    order = [child.findtext("direction-type/words") if child.tag == "direction" else "note"
             for child in bar if child.tag in {"direction", "note"}]
    assert order.index("(F)") == order.index("(Am)") + 2  # one note later, where G starts


def test_the_capo_mark_is_a_tempo_line_text_apart_from_the_first_shape() -> None:
    # Two plain texts at one spot are drawn as one by notation viewers.
    for document, part in ((_chord_document(guitar=True), None), (_chord_document(guitar=True), "guitar-tab"),
                           (_chord_document(guitar=False), None)):
        root = ET.fromstring(score_to_musicxml_text(document, only_part=part))
        (mark,) = [d for d in root.iter("direction") if "Capo 2" in d.findtext("direction-type/words", "")]
        assert mark.find("sound").get("tempo") == "120"


def test_midi_is_the_same_with_and_without_a_capo() -> None:
    document = _chord_document(guitar=False)
    with_capo = score_to_midi_bytes(document)
    document.pop("tabCapo")
    assert score_to_midi_bytes(document) == with_capo


@pytest.mark.skipif(not _XSD, reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
@pytest.mark.parametrize("guitar", [True, False])
def test_shape_export_validates_against_musicxml_schema(guitar: bool) -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(_XSD))
    document = _chord_document(guitar=guitar)
    document["measures"][1]["chordChanges"][1]["symbol"] = "G"
    assert schema.validate(etree.fromstring(score_to_musicxml_text(document).encode("utf-8"))), schema.error_log


def test_the_saved_score_reports_shapes_that_follow_chord_corrections(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        assert build(client, job_id)["capoShapes"] is None
        url = f"/api/jobs/{job_id}/score/tablature"
        # No guitar line: the capo alone is enough for someone playing from the chords.
        assert client.put(url, json={"bass": "bass", "guitar": None, "capo": {"guitar": 3}}).status_code == 200
        build(client, job_id, force=True)
        base = f"/api/jobs/{job_id}/score/corrections"
        revision = client.get(base).json()["revision"]
        operation = {"op": "set_chord", "target": {"measureIndex": 0}, "symbol": "Eb"}
        saved = client.post(base, json={"operation": operation, "expectedRevision": revision})
        assert saved.status_code == 200, saved.text
        details = client.get(f"/api/jobs/{job_id}/score/saved").json()
        assert details["hasShapeChords"] is True
        assert details["capoShapes"]["capo"] == 3 and details["capoShapes"]["chords"]["Eb"] == "C"
        text = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text
        assert "Capo 3, chord shapes in brackets" in text and "<words>(C)</words>" in text


def _shape_detail() -> dict:
    detail = copy.deepcopy(EDIT_DETAIL)
    detail["capoShapes"] = {"capo": 3, "chords": {"Dm": "Bm"}}
    return detail


def _render(detail: dict, *, edit: bool = False) -> str:
    toggle = """
const toggle={dataset:{action:"score-edit-toggle",jobId:"edit",focusKey:"x"},closest:()=>toggle};
await t.getListener("#jobs","click")({target:{closest:()=>toggle}});
"""
    return _run_node(
        f"""
t.setDetail("edit", {json.dumps(detail)});
t.renderScore({json.dumps(EDIT_JOB)});
{toggle if edit else ""}
console.log(JSON.stringify({{html:t.renderScore({json.dumps(EDIT_JOB)})}}));
"""
    )["html"]


def test_the_review_shows_the_shape_beside_the_concert_chord() -> None:
    html = _render(_shape_detail())
    assert 'Dm <span class="chord-shape">(Bm shape)</span>' in html
    assert "with the capo on fret 3, the shape to play is in brackets" in html
    assert 'Dm <span class="chord-shape">(Bm shape)</span></p>' in _render(_shape_detail(), edit=True)
    assert 'value="Dm"' in _render(_shape_detail(), edit=True)  # the correction stays at concert pitch
    split = _shape_detail()
    split["measures"][0].update(
        {"chordSymbol": None, "chordChanges": [{"beat": 0, "symbol": "Dm"}, {"beat": 2, "symbol": "constructor"}]}
    )
    html = _render(split)
    assert "(Bm shape)</span>" in html and "then constructor from beat 3" in html  # unknown text: no shape


def test_the_piano_roll_shows_the_shape_under_each_chord() -> None:
    html = _render(_shape_detail())
    assert re.search(r'<text class="roll-shape" data-chord="chord:0"[^>]*>Bm</text>', html)
    assert "Under a chord: the shape to play with the capo on fret 3" in html
    assert "roll-shape" not in _render(copy.deepcopy(EDIT_DETAIL))


def test_the_page_names_the_shapes_of_the_key_of_each_bar() -> None:
    detail = _shape_detail()
    detail["capoShapes"]["changes"] = [{"startMeasure": 1, "chords": {"Dm": "Cbm"}}, {"startMeasure": 1}, None]
    detail["measures"].append({**copy.deepcopy(detail["measures"][0]), "measureIndex": 1, "notes": []})
    html = _render(detail)
    assert re.findall(r'class="roll-shape" data-chord="chord:(\d)"[^>]*>([^<]+)<', html) == [("0", "Bm"), ("1", "C♭m")]
    assert 'Dm <span class="chord-shape">(Bm shape)' in html and 'Dm <span class="chord-shape">(C♭m shape)' in html


def test_without_a_capo_or_with_unsafe_data_nothing_is_added() -> None:
    assert "chord-shape" not in _render(copy.deepcopy(EDIT_DETAIL))
    for bad in ([], {"capo": 0, "chords": {"Dm": "Bm"}}, {"capo": 3, "chords": None}, {"capo": 3, "chords": {"Dm": 7}}):
        detail = copy.deepcopy(EDIT_DETAIL)
        detail["capoShapes"] = bad
        assert "chord-shape" not in _render(detail)
    detail = _shape_detail()
    detail["capoShapes"]["chords"]["Dm"] = "<img>"
    assert "<img>" not in _render(detail)
