"""Grace notes, marked by a musician (Cycle 434)."""

from __future__ import annotations

import json
import os
from xml.etree import ElementTree

import pytest

from app.grace_notes import leads_to, take_graces
from app.score_artifacts import validate_score_artifact
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import apply_corrections, correction_step, new_operation, validate_operation
from app.score_pipeline import score_export_document
from test_copy_drums import _groove_song
from test_old_drafts import _draft
from test_roll_corrections import _roll


def _song(notes: list[tuple], line: str = "mix_melody") -> dict:
    """Two bars of one line: ``(beat, length, MIDI note, technique or None, string, fret)``."""
    steps = []
    for bar in range(2):
        items = []
        for beat, length, midi, technique, *place in notes:
            if bar * 4 <= beat < bar * 4 + 4:
                items.append({"beat": beat - bar * 4, "durationBeats": length, "midiNote": midi,
                              **({"technique": {"played": None, "into": None, **technique}} if technique else {}),
                              **({"string": place[0], "fret": place[1]} if place else {})})
        steps.append({"op": "set_bar_notes", "target": {"measureIndex": bar}, "line": line, "notes": items})
    return apply_corrections(_draft(27), correction_step(steps))[0]


GRACE = {"played": "grace"}


def _root(document: dict) -> ElementTree.Element:
    validate_score_artifact(document)
    text = score_to_musicxml_text(score_export_document(document))
    assert "popex-note" not in text
    return ElementTree.fromstring(text)


def _melody(document: dict, bars: int = 2) -> list[tuple]:
    """``(bar, step or rest, ticks or "grace")`` of every note of the first part."""
    part = next(_root(document).iter("part"))
    divisions = int(part.findtext(".//divisions"))
    return [
        (bar, note.findtext("pitch/step") or "rest", "grace" if note.find("grace") is not None else int(note.findtext("duration")) / divisions)
        for bar, measure in enumerate(part.findall("measure")[:bars]) for note in measure.findall("note")
    ]


def test_a_grace_note_before_the_beat_gives_its_place_back() -> None:
    plain = _song([(0.0, 0.75, 60, None), (0.75, 0.25, 62, None), (1.0, 1.0, 64, None)])
    grace = _song([(0.0, 0.75, 60, None), (0.75, 0.25, 62, GRACE), (1.0, 1.0, 64, None)])
    assert _melody(plain, 1)[:3] == [(0, "C", 0.75), (0, "D", 0.25), (0, "E", 1.0)]
    assert _melody(grace, 1)[:3] == [(0, "C", 1.0), (0, "D", "grace"), (0, "E", 1.0)]
    # The sound is as it was.
    assert score_to_midi_bytes(score_export_document(plain)) == score_to_midi_bytes(score_export_document(grace))


def test_a_grace_note_on_the_beat_gives_the_beat_to_its_note() -> None:
    grace = _song([(1.0, 0.125, 62, GRACE), (1.125, 0.875, 64, None)])
    assert _melody(grace, 1)[:3] == [(0, "rest", 1.0), (0, "D", "grace"), (0, "E", 1.0)]


def test_a_note_moved_onto_the_beat_ends_simply_too() -> None:
    alone = _song([(1.0, 0.125, 62, GRACE), (1.125, 1.0, 64, None)])
    assert _melody(alone, 1)[1:4] == [(0, "D", "grace"), (0, "E", 1.0), (0, "rest", 2.0)]
    held = _song([(1.0, 0.125, 62, GRACE), (1.125, 1.125, 64, None), (2.25, 0.75, 65, None)])
    assert [item for item in _melody(held, 1) if item[1] == "E"] == [(0, "E", 1.0), (0, "E", 0.25)]


def test_a_note_struck_together_with_its_neighbour_can_be_its_grace_note() -> None:
    assert _melody(_song([(0.0, 1.0, 62, GRACE), (0.0, 1.0, 64, None)]), 1)[:2] == [(0, "D", "grace"), (0, "E", 1.0)]


def test_a_grace_note_stands_in_the_bar_of_the_note_it_leads_to() -> None:
    grace = _song([(3.0, 0.75, 60, None), (3.75, 0.25, 62, GRACE), (4.0, 1.0, 64, None)])
    assert [item for item in _melody(grace) if item[1] != "rest"] == [(0, "C", 1.0), (1, "D", "grace"), (1, "E", 1.0)]


def test_several_grace_notes_are_beamed_and_one_has_a_stroke() -> None:
    run = _song([(1.5, 0.25, 60, GRACE), (1.75, 0.25, 62, GRACE), (2.0, 1.0, 64, None)])
    notes = [note for note in next(_root(run).iter("part")).iter("note") if note.find("grace") is not None]
    assert [[beam.text for beam in note.findall("beam")] for note in notes] == [["begin", "begin"], ["end", "end"]]
    assert all(note.find("grace").get("slash") is None and note.findtext("type") == "16th" for note in notes)
    one = next(note for note in next(_root(_song([(1.75, 0.25, 62, GRACE), (2.0, 1.0, 64, None)])).iter("part")).iter("note") if note.find("grace") is not None)
    assert one.find("grace").get("slash") == "yes" and one.findtext("type") == "eighth"


def test_a_hammered_grace_note_stands_on_both_staves_of_a_tab() -> None:
    document = _song([(0.0, 0.75, 43, None, 1, 0), (0.75, 0.25, 48, {"played": "grace", "into": "legato"}, 1, 5), (1.0, 1.0, 50, None, 1, 7)], "mix_bass")
    part = next(part for part in _root(document).iter("part") if part.find(".//staff-details") is not None)
    notes = [note for note in part.iter("note") if note.find("grace") is not None]
    assert [note.findtext("staff") for note in notes] == ["1", "2"]
    assert notes[1].findtext("notations/technical/fret") == "5"
    assert notes[1].find("notations/technical/hammer-on").get("type") == "start"
    assert [slur.get("type") for note in part.iter("note") if note.findtext("staff") == "1" for slur in note.iter("slur")] == ["start", "stop"]


def test_a_join_to_a_grace_note_that_the_tab_leaves_out_is_not_begun_there() -> None:
    # No string reaches the last note, so the TAB has neither it nor its grace note (Cycle 437).
    document = _song([(0.0, 0.75, 43, {"into": "legato"}, 1, 0), (0.75, 0.25, 48, {"played": "grace"}, 1, 5), (1.0, 1.0, 84, None)], "mix_bass")
    part = next(part for part in _root(document).iter("part") if part.find(".//staff-details") is not None)
    joins = {staff: [slur.get("type") for note in part.iter("note") if note.findtext("staff") == staff for slur in note.iter("slur")] for staff in "12"}
    assert joins == {"1": ["start", "stop"], "2": []} and part.find(".//hammer-on") is None


def test_a_slurred_grace_note_has_its_slur() -> None:
    document = _song([(0.75, 0.25, 62, {"played": "grace", "into": "slur"}), (1.0, 1.0, 64, None)])
    assert [slur.get("type") for slur in next(_root(document).iter("part")).iter("slur")] == ["start", "stop"]


def test_a_grace_note_whose_note_is_gone_is_written_plainly() -> None:
    notes = [{"id": "g", "sourceKind": "vocals", "quantizedBeat": 0.75, "quantizedEndBeat": 1.0, "midiNote": 60, "technique": {"played": "grace", "into": None}},
             {"id": "far", "sourceKind": "vocals", "quantizedBeat": 2.0, "quantizedEndBeat": 3.0, "midiNote": 62, "technique": None},
             {"id": "other", "sourceKind": "bass", "quantizedBeat": 1.0, "quantizedEndBeat": 3.0, "midiNote": 40, "technique": None}]
    assert leads_to(notes[0], notes) is None
    assert take_graces(notes) == (notes, [])


def test_only_a_note_that_leads_to_another_becomes_one() -> None:
    document = _song([(0.0, 1.0, 60, None), (1.0, 1.0, 62, None), (1.5, 0.5, 64, None)])
    marked = {}
    for note in document["measures"][0]["notes"]:
        if note["sourceKind"] == "mix_melody":
            operation = new_operation({"op": "set_technique", "target": {"noteId": note["id"]}, "played": "grace", "into": None})
            marked[note["quantizedBeat"]] = bool(apply_corrections(document, [operation])[1]["applied"])
    assert marked == {0.0: False, 1.0: True, 1.5: False}


def test_the_page_offers_a_grace_note_where_one_can_stand() -> None:
    song = _groove_song()
    song["measures"][0]["notes"] = [
        {"id": f"m{index}", "midiNote": 60, "noteName": "C4", "sourceKind": "mix_melody", "quantizedBeat": at,
         "quantizedEndBeat": at + 0.25, "quantizedDurationBeats": 0.25, "tab": None} for index, at in enumerate((0, 1.75, 2))]
    result = _roll(f"const g={json.dumps(song)};" + """
t.setDetail("s",g);R.rollChoices.set("s","m1");const made=g.measures[0].notes.map(note=>R.rollOperation(g,note,"played:grace"));
console.log(JSON.stringify({panel:R.renderRollPanel(job,g),made}));
""")
    assert [item and item["operation"]["played"] for item in result["made"]] == [None, "grace", None]
    assert validate_operation(result["made"][1]["operation"]) and 'value="played:grace"' in result["panel"]


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
@pytest.mark.parametrize("line", ("mix_melody", "mix_chords", "mix_bass"))
def test_grace_notes_validate_against_musicxml_schema(line: str) -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    document = _song([(0.0, 0.5, 43, None), (0.5, 0.25, 44, GRACE), (0.75, 0.25, 46, GRACE), (1.0, 1.0, 48, None), (1.75, 0.25, 49, GRACE), (2.0, 1.0, 50, None)], line)
    text = score_to_musicxml_text(score_export_document(document))
    assert text.count("<grace") >= 3
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log
