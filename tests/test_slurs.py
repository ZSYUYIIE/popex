"""Slurs over notes of any part without a tablature (Cycle 433)."""

from __future__ import annotations

import json
import os
from xml.etree import ElementTree

import pytest

from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_construction import score_to_musicxml_text
from app.score_corrections import apply_corrections, correction_step, new_operation, note_step, validate_operation
from app.score_pipeline import score_export_document
from test_copy_drums import _groove_song
from test_old_drafts import _draft
from test_playing_techniques import _at, _line
from test_roll_corrections import _roll

TUNE = [(0.0, 0.5, 60), (0.5, 0.5, 62), (1.0, 1.0, 64), (2.0, 0.5, 65), (2.5, 1.5, 67)]


def _tune(notes=TUNE, slurred=(), bars: int = 2) -> dict:
    """The melody of the first bars, each note at its beat of the song."""
    steps = [
        {"op": "set_bar_notes", "target": {"measureIndex": bar}, "line": "mix_melody", "notes": [
            {"beat": beat - 4 * bar, "durationBeats": length, "midiNote": midi,
             **({"technique": {"played": None, "into": "slur"}} if beat in slurred else {})}
            for beat, length, midi in notes if 4 * bar <= beat < 4 * bar + 4
        ]} for bar in range(bars)
    ]
    return apply_corrections(_draft(27), correction_step(steps))[0]


def _slurs(document: dict) -> list[tuple[str, int, float, str]]:
    """Kind, number, beat in the song and step of every slur end in the file."""
    text = score_to_musicxml_text(score_export_document(document))
    assert "popex-note" not in text
    root = ElementTree.fromstring(text)
    found = []
    for part in root.iter("part"):
        divisions, now, start = 1, 0.0, 0.0
        for item in part.iter():
            if item.tag == "divisions":
                divisions = int(item.text)
        for measure in part.findall("measure"):
            for item in measure:
                length = float(item.findtext("duration") or 0) / divisions
                if item.tag == "backup":
                    now -= length
                elif item.tag == "forward":
                    now += length
                elif item.tag == "note":
                    if item.find("chord") is None:
                        start, now = now, now + length
                    for slur in item.iter("slur"):
                        found.append((slur.get("type"), int(slur.get("number")), start, item.findtext("pitch/step")))
    return found


def test_a_run_of_slurred_notes_is_one_slur() -> None:
    assert _slurs(_tune(slurred=(0.0, 0.5))) == [("start", 1, 0.0, "C"), ("stop", 1, 1.0, "E")]
    assert _slurs(_tune(slurred=(0.0, 2.0))) == [("start", 1, 0.0, "C"), ("stop", 1, 0.5, "D"), ("start", 1, 2.0, "F"), ("stop", 1, 3.0, "G")]  # G is tied
    assert _slurs(_tune()) == []


def test_two_slurs_can_meet_at_no_note_but_follow_each_other() -> None:
    assert [item[:3] for item in _slurs(_tune(slurred=(0.0, 1.0)))] == [("start", 1, 0.0), ("stop", 1, 0.5), ("start", 1, 1.0), ("stop", 1, 2.0)]


def test_a_slur_goes_over_the_bar_line_and_to_the_end_of_a_tied_note() -> None:
    notes = [(3.0, 1.0, 60), (4.0, 2.5, 64)]
    kinds = _slurs(_tune(notes, slurred=(3.0,)))
    assert [item[0] for item in kinds] == ["start", "stop"]
    assert kinds[0][2] == 3.0 and kinds[1][2] >= 4.0
    tied = _slurs(_tune([(0.5, 2.0, 60), (2.5, 0.5, 62), (3.5, 2.0, 64)], slurred=(0.5, 2.5)))
    assert [item[0] for item in tied] == ["start", "stop"] and tied[0][2] == 0.5 and tied[1][2] > 3.5


def test_a_chord_takes_one_slur() -> None:
    notes = [(0.0, 1.0, 60), (0.0, 1.0, 64), (1.0, 1.0, 62), (1.0, 1.0, 65)]
    assert len(_slurs(_tune(notes, slurred=(0.0,)))) == 2


def test_a_slur_needs_a_note_that_follows_soon() -> None:
    document = _tune([(0.0, 0.5, 60), (3.0, 0.5, 62)])
    first, last = sorted((note for measure in document["measures"][:2] for note in measure["notes"] if note["sourceKind"] == "mix_melody"),
                         key=lambda note: note["quantizedBeat"])[:2]
    for note in (first,):
        operation = new_operation({"op": "set_technique", "target": {"noteId": note["id"]}, "played": None, "into": "slur"})
        _corrected, report = apply_corrections(document, [operation])
        assert report["notApplicable"] and "follows soon" in report["notApplicable"][0]["reason"]
    assert last["midiNote"] == 62


def test_a_slur_stays_with_its_note_but_not_on_strings() -> None:
    document = _tune(slurred=(0.0,))
    note = next(note for note in document["measures"][0]["notes"] if note.get("technique"))
    validate_score_artifact(document)

    def moved(line: str) -> dict:
        after = apply_corrections(document, note_step([{"op": "set_line", "target": {"noteId": note["id"]}, "line": line}]))[0]
        validate_score_artifact(after)
        return next(item for item in after["measures"][0]["notes"] if item["id"] == note["id"])

    assert moved("mix_chords")["technique"]["into"] == "slur"
    assert moved("mix_bass")["tab"] and "technique" not in moved("mix_bass")
    fretted = next(item for measure in document["measures"] for item in measure["notes"] if item.get("tab"))
    refused = apply_corrections(document, [new_operation({"op": "set_technique", "target": {"noteId": fretted["id"]}, "played": None, "into": "slur"})])[1]
    assert refused["notApplicable"][0]["reason"] == "That slur has no hammer-on or pull-off on these strings."
    fretted["technique"] = {"played": None, "into": "slur"}
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(document)


def test_how_notes_are_joined_goes_along_when_a_line_gets_strings_or_loses_them() -> None:
    def mark(into: str | None, played: str | None = None) -> dict:
        return {"op": "set_technique", "played": played, "into": into}

    def joined(document: dict, note: dict, operation: dict) -> tuple:
        after, report = apply_corrections(document, [new_operation({**operation, "target": {"noteId": note["id"]}})])
        validate_score_artifact(after)
        found = next(item for measure in after["measures"] for item in measure["notes"] if item["id"] == note["id"])
        return found.get("technique"), [item["reason"] for item in report["notApplicable"]]

    bass = _line()
    first = _at(bass, 0.0)
    assert joined(bass, first, mark("slur", "accent")) == ({"played": "accent", "into": "legato"}, [])
    last = max((note for note in bass["measures"][0]["notes"] if note.get("tab")), key=lambda note: note["quantizedBeat"])
    assert joined(bass, last, mark("slur", "accent")) == ({"played": "accent", "into": None}, [])  # nothing follows on its string
    tune = _tune()
    note = min((note for note in tune["measures"][0]["notes"] if note["sourceKind"] == "mix_melody"), key=lambda note: note["quantizedBeat"])
    assert joined(tune, note, mark("legato", "tap")) == ({"played": None, "into": "slur"}, [])
    assert joined(tune, note, mark("slide", "tenuto")) == ({"played": "tenuto", "into": None}, [])
    assert joined(tune, note, mark("slide", "tap")) == (None, ["The note is not on a tablature line."])


def test_the_page_slurs_the_chosen_notes_up_to_the_last() -> None:
    song = _groove_song()
    song["measures"][0]["notes"] = [
        {"id": f"m{at}", "midiNote": 60 + at, "noteName": "C4", "sourceKind": "mix_melody", "quantizedBeat": at,
         "quantizedEndBeat": at + 1, "quantizedDurationBeats": 1, "tab": None} for at in range(4)]
    result = _roll(f"const g={json.dumps(song)};" + """
t.setDetail("s",g);const all=g.measures[0].notes,items=list=>list.map(note=>({note,index:0}));R.rollChoices.set("s","m0");
console.log(JSON.stringify({panel:R.renderRollPanel(job,g),three:R.groupOperations(g,items(all.slice(0,3)),"into:slur"),one:R.rollOperation(g,all[0],"into:slur"),
end:R.rollOperation(g,all[3],"into:slur"),slide:R.rollOperation(g,all[0],"into:slide"),apart:R.groupOperations(g,items(all.slice(0,3)),"into:")}));
""")
    assert [item["target"]["noteId"] for item in result["three"]["operations"]] == ["m0", "m1"]
    assert all(validate_operation(item)["into"] == "slur" for item in result["three"]["operations"])
    assert result["one"]["operation"]["into"] == "slur" and result["end"] is None and result["slide"] is None
    assert len(result["apart"]["operations"]) == 3
    assert 'value="into:slur"' in result["panel"] and "into:legato" not in result["panel"]


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_slurs_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    document = _tune(slurred=(0.0, 0.5, 2.0))
    for note in document["measures"][0]["notes"]:
        if note.get("technique"):
            note["technique"]["played"] = "tenuto"
    text = score_to_musicxml_text(score_export_document(document))
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_each_hand_has_a_slur_of_its_own() -> None:
    from app.playing_techniques import NOTE_MARK, write_slurs

    def slurred(order: list[tuple[str, str]], run: list[list[str]]) -> list[tuple[str, str, str]]:
        root = ElementTree.fromstring("<score><part/></score>")
        for name, staff in order:
            ElementTree.SubElement(ElementTree.SubElement(root[0], "note", {NOTE_MARK: name}), "staff").text = staff
        write_slurs(root, [run])
        return [(note.get(NOTE_MARK), slur.get("number"), slur.get("type")) for note in root.iter("note") for slur in note.iter("slur")]

    both = [("a", "1"), ("b", "1"), ("c", "2"), ("d", "2")]
    assert slurred(both, [["a", "c"], ["b"], ["d"]]) == [("a", "1", "start"), ("b", "1", "stop"), ("c", "1", "start"), ("d", "1", "stop")]
    assert slurred(both, [["a"], ["c"]]) == [("a", "1", "start"), ("c", "1", "stop")]
    assert slurred(both, [["c"], ["a"]]) == []  # its end would come before its start in the file
