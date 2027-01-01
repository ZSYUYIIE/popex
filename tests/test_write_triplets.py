"""Triplets can be written when notes are corrected (Cycle 364)."""

from __future__ import annotations

import json
from xml.etree import ElementTree

import pytest

from app.score_artifacts import validate_score_artifact
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text, swung_beat
from app.score_corrections import CorrectionError, apply_corrections, new_operation, takes_triplets, validate_operation
from app.score_pipeline import score_export_document
from test_old_drafts import _draft
from test_roll_corrections import SONG, _roll

THIRD = 1 / 3


def written(line: str, beat: float, length: float = THIRD, pitch: int = 45, bar: int = 0) -> dict:
    return new_operation(
        {"op": "add_note", "measureIndex": bar, "beat": beat, "durationBeats": length, "midiNote": pitch, "line": line}
    )


def emptied(draft: dict) -> tuple[list[dict], str]:
    """Corrections that leave out every note, and a line to write on."""
    notes = [note for measure in draft["measures"] for note in measure["notes"]]
    return [new_operation({"op": "delete_note", "target": {"noteId": note["id"]}}) for note in notes], notes[0]["sourceKind"]


def test_places_on_thirds_are_kept_as_a_prediction_has_them() -> None:
    kept = validate_operation({"op": "add_note", "measureIndex": 0, "beat": 0.333333333, "durationBeats": 0.6666667,
                               "midiNote": 60, "line": "bass"})
    assert (kept["beat"], kept["durationBeats"]) == (1 / 3, 2 / 3)
    for beat, length in ((0.3, 1), (0.333, 1), (0, 0.1), (12, 1), (float("nan"), 1), (True, 1), (0, 0.0625)):
        with pytest.raises(CorrectionError):
            validate_operation({"op": "add_note", "measureIndex": 0, "beat": beat, "durationBeats": length, "midiNote": 60, "line": "bass"})


@pytest.mark.parametrize("version", (12, 19, 22, 27))
def test_a_triplet_is_written_as_one_bracketed_group(version: int) -> None:
    draft = _draft(version)
    gone, line = emptied(draft)
    corrected, report = apply_corrections(draft, gone + [written(line, beat) for beat in (1.0, 1 + THIRD, 1 + 2 * THIRD)])
    assert not report["notApplicable"]
    validate_score_artifact(corrected)
    grid = next(grid for grid in corrected["rhythmGrids"] if grid["sourceKind"] == line)
    heard = next(grid for grid in draft["rhythmGrids"] if grid["sourceKind"] == line)
    assert grid["tripletBeats"] == heard["tripletBeats"] and grid.get("writtenTripletBeats", 0) + grid["tripletBeats"] >= 1
    groups = tuplets(corrected)
    assert groups.count("start") == groups.count("stop") >= 1


def sheet(document: dict) -> ElementTree.Element:
    text = score_to_musicxml_text(score_export_document(document))
    return ElementTree.fromstring(text)


def tuplets(document: dict) -> list[str]:
    return [item.get("type") for item in sheet(document).iter("tuplet")]


@pytest.mark.parametrize("places", (
    [(0, 0.25), (THIRD, THIRD), (0.5, 0.5)],  # halfway from sixteenths to a triplet
    [(0, THIRD), (THIRD, 0.5), (0.75, 0.25)],
    [(0.25, 5 / 12), (2.5, 2 / 3)],
    [(0, 2 / 3), (2 / 3, 2 / 3), (4 / 3, 2 / 3)],
    [(3 + 2 * THIRD, 2 / 3)],  # over the bar line
))
def test_every_place_gives_a_sheet_and_a_midi_file(places: list[tuple[float, float]]) -> None:
    draft = _draft(27)
    gone, line = emptied(draft)
    for swing in (None, {"ratio": 0.7, "swungOnsets": 40, "straightOnsets": 2}):
        draft["timing"]["swing"] = swing
        if swing:
            for grid in draft["rhythmGrids"]:
                grid.update(unit="eighth", unitBeats=0.5, reason="swing", tripletBeats=0)
        corrected, report = apply_corrections(draft, gone + [written(line, beat, length) for beat, length in places])
        assert not report["notApplicable"]
        validate_score_artifact(corrected)
        for note in sheet(corrected).iter("note"):
            assert note.find("rest") is not None or note.find("type") is not None, ElementTree.tostring(note)
        assert score_to_midi_bytes(score_export_document(corrected))[:4] == b"MThd"


def test_triplets_are_even_in_a_song_that_swings() -> None:
    assert [swung_beat(beat, 0.66) for beat in (1.0, 1 + THIRD, 1 + 2 * THIRD)] == [1.0, 1 + THIRD, 1 + 2 * THIRD]
    assert swung_beat(1.5, 0.66) == pytest.approx(1.66)


def test_scores_that_count_in_threes_or_are_too_old_say_so() -> None:
    old, compound = _draft(11), _draft(27)
    compound["timing"]["compound"] = True
    for draft, reason in ((old, "draft it again"), (compound, "divide in three")):
        line = draft["measures"][0]["notes"][0]["sourceKind"] if draft["measures"][0]["notes"] else "mix_melody"
        _corrected, report = apply_corrections(draft, [written(line, THIRD)])
        assert not takes_triplets(draft) and reason in report["notApplicable"][0]["reason"]
    assert takes_triplets(_draft(12))


SONG_3 = {
    **SONG, "takesTriplets": True,
    "measures": [{"measureIndex": 0, "startSeconds": 0.0, "endSeconds": 2.0, "harmony": [], "notes": [
        {**SONG["measures"][0]["notes"][0], "id": name, "quantizedBeat": beat, "quantizedDurationBeats": length}
        for name, beat, length in (("a", 0, 0.25), ("b", 0.25, 0.25), ("c", 0.5, 0.5), ("d", 1, 0.5), ("e", 1.5, 0.25), ("f", 1.75, 0.25),
                                   ("g", 2, 0.75), ("h", 2.75, 0.5), ("i", 3.25, 0.75))
    ]}],
}


def _page(body: str) -> dict:
    return _roll(f"document.getElementById=()=>null;const three={json.dumps(SONG_3)};t.setDetail('s',three);const at=id=>R.rollOrder(three).find(item=>item.note.id===id);" + body)


def test_the_steps_of_the_roll_write_triplets() -> None:
    result = _page("""
const go=(id,change)=>R.rollOperation(three,at(id).note,change)?.operation??null,quarter=go("b","later");
R.setSteps("s","third");const third={later:go("b","later"),back:go("d","earlier"),longer:go("a","longer"),end:go("i","later"),shortest:go("a","shorter")};
R.rollPlaces.set("s",{midi:60,measureIndex:0,beat:1/3,durationBeats:1/3,line:"mix_melody"});const place=R.renderRollPanel(job,three);R.rollPlaces.clear();
const plain=R.rollOperation({...three,takesTriplets:false},at("b").note,"later").operation;
R.setSteps("s","quarter");const moved={...at("b").note,quantizedBeat:1/3,quantizedDurationBeats:1/3};
console.log(JSON.stringify({quarter,third,place,plain,grown:R.rollOperation(three,moved,"longer").operation,typed:[1.33,.67,.17,.5,.3,2].map(R.typedBeat),after:R.noteEnd(three,moved)}));
""")
    assert (result["quarter"]["beat"], result["plain"]["beat"]) == (0.5, 0.5)
    third = result["third"]
    assert (third["later"]["beat"], third["later"]["durationBeats"]) == (1 / 3, 1 / 3)
    assert (third["back"]["beat"], third["back"]["durationBeats"]) == (2 / 3, 1 / 3)
    assert third["longer"]["durationBeats"] == 1 / 3 and third["end"]["beat"] == 3 + 1 / 3 and third["shortest"] is None
    assert '<option value="0.3333333333333333" selected>triplet eighth</option>' in result["place"]
    assert '<option value="third" selected>Eighth triplets</option>' in result["place"]
    # A note that is on a third stays there when it grows, also in sixteenth steps.
    assert (result["grown"]["beat"], result["grown"]["durationBeats"]) == (1 / 3, 2 / 3)
    assert result["typed"] == [4 / 3, 2 / 3, 1 / 6, 0.5, 0.3, 2] and result["after"] == {"measureIndex": 0, "beat": 2 / 3}
    for operation in (result["quarter"], result["grown"], *third.values()):
        assert operation is None or validate_operation(operation)


def test_three_notes_become_one_even_triplet() -> None:
    result = _page("""
const make=(...ids)=>R.groupOperations(three,ids.map(at),"triplet");
console.log(JSON.stringify({one:make("c","a","b"),two:make("d","e","f"),wide:make("g","h","i"),pair:make("a","b"),far:make("a","d","g"),four:make("a","b","c","d")}));
""")
    assert result["pair"] is result["far"] is result["four"] is None
    # On one string, too: each note goes where its neighbour has made room.
    for name, places in (("one", [0, 1 / 3, 2 / 3]), ("two", [1, 4 / 3, 5 / 3]), ("wide", [2, 8 / 3, 10 / 3])):
        operations = [validate_operation(item) for item in result[name]["operations"]]
        assert sorted(item["beat"] for item in operations) == places
        assert {item["durationBeats"] for item in operations} == ({2 / 3} if name == "wide" else {1 / 3})
        spans = {note["id"]: (note["quantizedBeat"], note["quantizedBeat"] + note["quantizedDurationBeats"]) for note in SONG_3["measures"][0]["notes"]}
        for item in operations:
            start, end = item["beat"], item["beat"] + item["durationBeats"]
            assert all(end <= a + 1e-9 or start >= b - 1e-9 for key, (a, b) in spans.items() if key != item["target"]["noteId"]), name
            spans[item["target"]["noteId"]] = (start, end)
    assert "a triplet over beat 1." in result["one"]["said"] and "over beats 3 and 4" in result["wide"]["said"]


def test_three_notes_over_four_beats_are_one_half_note_triplet() -> None:
    draft = _draft(27)
    gone, line = emptied(draft)
    places = (0.0, 4 * THIRD, 8 * THIRD)
    corrected, report = apply_corrections(draft, gone + [written(line, beat, 4 * THIRD) for beat in places])
    assert not report["notApplicable"]
    validate_score_artifact(corrected)
    bar = next(part for part in sheet(corrected).iter("part")).find("measure")
    notes = [note for note in bar.iter("note") if note.find("pitch") is not None and note.findtext("staff", "1") == "1"]
    assert [(note.findtext("type"), note.findtext("duration"), note.find("dot")) for note in notes] == [("half", "640", None)] * 3
    assert [note.findtext("time-modification/actual-notes") for note in notes] == ["3"] * 3
    assert not list(bar.iter("tie"))


def test_a_long_and_a_short_note_share_a_half_note_triplet_only_with_both_places() -> None:
    from app.score_construction import _lane_tuplet_groups

    assert _lane_tuplet_groups([(0, 640), (640, 1280)], 1920) == [(0, 1920, 3, 2)]  # the last third is silent
    assert _lane_tuplet_groups([(960, 1600), (1600, 2240), (2240, 2880)], 2880) == [(960, 2880, 3, 2)]  # from beat 3 of 6/4
    for spans in ([(0, 640)], [(0, 640), (640, 960), (960, 1280)], [(480, 1120), (1120, 1760), (1760, 2400)]):
        assert all(end - start < 1920 for start, end, _actual, _normal in _lane_tuplet_groups(spans, 2400))


def test_the_page_spreads_three_notes_over_four_beats() -> None:
    result = _page("""
const placed=(id,beat)=>({note:{...at("a").note,id,quantizedBeat:beat,quantizedDurationBeats:1},index:0});
const make=(...beats)=>R.groupOperations(three,beats.map((beat,count)=>placed("n"+count,beat)),"triplet");
console.log(JSON.stringify({half:make(0,1.25,2.75),quarters:make(0,1,2),late:make(1,2.25,3.75)}));
""")
    assert [round(item["beat"], 6) for item in sorted(result["half"]["operations"], key=lambda item: item["beat"])] == [0, 1.333333, 2.666667]
    assert all(validate_operation(item)["durationBeats"] == pytest.approx(4 / 3) for item in result["half"]["operations"])
    assert "over beats 1 to 4" in result["half"]["said"] and result["quarters"] is result["late"] is None
