"""A note in the wrong line can be moved to the right one (Cycle 118)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.score_artifacts import validate_score_artifact
from app.score_corrections import CorrectionError, apply_corrections, new_operation, validate_operation
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_score_corrections import EDIT_DETAIL, EDIT_JOB, add, build, client_for, notes_of, saved, stored_document
from test_score_tablature import create_stem_job, musicxml


def move(note_id: str, line: str):
    return {"op": "set_line", "target": {"noteId": note_id}, "line": line}


@pytest.fixture
def score(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        yield client, job_id, stored_document(settings, job_id)


def by_id(document, note_id: str):
    return next(note for note in notes_of(document) if note["id"] == note_id)


def lines_of(document) -> list[str]:
    return [grid["sourceKind"] for grid in document["rhythmGrids"]]


def test_a_note_moves_with_its_pitch_and_time(score) -> None:
    client, job_id, document = score
    bass = next(note for note in notes_of(document) if note["sourceKind"] == "bass" and note["tab"]["status"] == "assigned")
    other = next(line for line in lines_of(document) if line != "bass")
    response = add(client, job_id, 0, move(bass["id"], other))
    assert response.status_code == 200 and response.json()["review"]["notes"][bass["id"]]["line"] == "bass"
    moved = by_id(saved(client, job_id), bass["id"])
    assert moved["sourceKind"] == other and moved["tab"] is None  # that line is on a staff without TAB
    for key in ("midiNote", "startSeconds", "endSeconds", "quantizedBeat", "quantizedEndBeat", "confidence"):
        assert moved[key] == bass[key]
    root = musicxml(client, job_id)
    assert sum(1 for _ in root.iter("fret")) == document["counts"]["fingeredTabNotes"] - 1
    assert saved(client, job_id)["counts"]["tabNotes"] == document["counts"]["tabNotes"] - 1

    # Back where it was, by hand or with undo, nothing is marked as edited.
    assert add(client, job_id, 1, move(bass["id"], "bass")).status_code == 200
    detail = saved(client, job_id)
    assert by_id(detail, bass["id"])["tab"]["status"] == "assigned"
    client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 2})
    client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 3})
    assert by_id(saved(client, job_id), bass["id"])["sourceKind"] == "bass"


def test_a_note_moved_to_a_fretted_line_is_fingered(score) -> None:
    _client, _job_id, document = score
    note = next(note for note in notes_of(document) if note["sourceKind"] != "bass")
    low = copy.deepcopy(document)
    by_id(low, note["id"])["midiNote"] = 40
    corrected, report = apply_corrections(low, [new_operation(move(note["id"], "bass"))])
    tab = by_id(corrected, note["id"])["tab"]
    assert report["applied"] and tab["instrument"] == "bass" and tab["status"] == "assigned"
    assert document["tablature"]["instruments"][0]["strings"][tab["string"] - 1] + tab["fret"] == 40
    validate_score_artifact(corrected)
    # A string that still sounds is not taken; a note out of reach says so.
    high = copy.deepcopy(document)
    by_id(high, note["id"])["midiNote"] = 100
    corrected, _report = apply_corrections(high, [new_operation(move(note["id"], "bass"))])
    assert by_id(corrected, note["id"])["tab"] == {"instrument": "bass", "status": "out_of_range", "string": None, "fret": None}


def test_no_string_is_asked_to_hold_two_notes(score) -> None:
    _client, _job_id, document = score
    held = next(note for note in notes_of(document) if note["sourceKind"] == "bass" and note["tab"]["status"] == "assigned")
    note = next(note for note in notes_of(document) if note["sourceKind"] != "bass")
    low = copy.deepcopy(document)
    by_id(low, note["id"]).update(
        midiNote=held["midiNote"], quantizedBeat=held["quantizedBeat"], quantizedEndBeat=held["quantizedEndBeat"],
        quantizedDurationBeats=held["quantizedDurationBeats"],
    )
    corrected, _report = apply_corrections(low, [new_operation(move(note["id"], "bass"))])
    tab = by_id(corrected, note["id"])["tab"]
    assert tab["status"] == "unplayable" or tab["string"] != held["tab"]["string"]


def test_lines_the_score_does_not_have_are_refused(score) -> None:
    client, job_id, document = score
    note = notes_of(document)[0]
    missing = next(line for line in ("mix_chords", "mix_bass", "vocals") if line not in lines_of(document))
    refused = add(client, job_id, 0, move(note["id"], missing))
    assert refused.status_code == 422 and "not in this score" in refused.json()["detail"]
    for bad in ({"line": "drums"}, {"line": None}, {"target": {}}, {"extra": 1}):
        with pytest.raises(CorrectionError):
            validate_operation({**move(note["id"], "bass"), **bad})


def test_a_triplet_note_needs_a_line_with_triplets(score) -> None:
    _client, _job_id, document = score
    third = copy.deepcopy(document)
    note = next(note for note in notes_of(third) if note["sourceKind"] != "bass")
    note.update(quantizedBeat=note["quantizedBeat"] + 1 / 3, quantizedEndBeat=note["quantizedBeat"] + 2 / 3, quantizedDurationBeats=1 / 3)
    grid = next(grid for grid in third["rhythmGrids"] if grid["sourceKind"] == "bass")
    _corrected, report = apply_corrections(third, [new_operation(move(note["id"], "bass"))])
    assert "triplet" in report["notApplicable"][0]["reason"]
    grid["tripletBeats"] = 2
    corrected, report = apply_corrections(third, [new_operation(move(note["id"], "bass"))])
    assert report["applied"] and next(g for g in corrected["rhythmGrids"] if g["sourceKind"] == "bass")["tripletBeats"] == 3
    assert grid["tripletBeats"] == 2  # the saved score is not touched


def test_the_page_offers_the_lines_of_the_score() -> None:
    detail = copy.deepcopy(EDIT_DETAIL)
    detail["rhythmGrids"] = [{"sourceKind": "mix_melody"}, {"sourceKind": "mix_chords"}]
    detail["measures"][0]["notes"][0].update(sourceKind="mix_chords", tab=None)
    detail["corrections"]["review"]["notes"]["b1"].update(line="mix_melody", noteName="B1")
    one_line = {**detail, "rhythmGrids": [{"sourceKind": "mix_chords"}]}
    result = _run_node(
        f"""
const job={json.dumps(EDIT_JOB)},click=t.getListener("#jobs","click"),toggle={{dataset:{{action:"score-edit-toggle",jobId:"edit"}},closest:()=>toggle}},sent=[];
t.setDetail("edit",{json.dumps(detail)});
await click({{target:toggle}});
const html=t.renderScore(job);
t.setFetch(async(url,options)=>{{if(options?.method==="POST")sent.push(JSON.parse(options.body).operation);return {{ok:true,status:200,json:async()=>({{}})}}}});
const select={{value:"mix_melody",dataset:{{action:"correction-line",jobId:"edit",noteId:"b1"}},closest:()=>select}};
await t.getListener("#jobs","change")({{target:select}});
t.setDetail("edit",{json.dumps(one_line)});
console.log(JSON.stringify({{html,single:t.renderScore(job),sent}}));
"""
    )
    assert 'aria-label="Line of B1"' in result["html"] and '<option value="mix_chords" selected>chord notes</option>' in result["html"]
    assert "edited · was in the melody of the mix" in result["html"]
    assert result["sent"] == [{"op": "set_line", "target": {"noteId": "b1"}, "line": "mix_melody"}]
    assert "correction-line" not in result["single"]
