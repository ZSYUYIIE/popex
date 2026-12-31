"""Corrections can add missing notes and drum hits (cycle 68)."""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.score_corrections import CorrectionError, validate_operation
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_corrections import (
    EDIT_DETAIL,
    EDIT_JOB,
    add,
    build,
    client_for,
    hits_of,
    notes_of,
    saved,
    score_file_digest,
)
from test_score_percussion import create_drum_job
from test_score_tablature import create_stem_job


def test_add_operations_are_validated():
    note = {"op": "add_note", "measureIndex": 0, "beat": 2.5, "durationBeats": 1, "midiNote": 40, "line": "bass"}
    assert validate_operation(note)["line"] == "bass"
    hit = {"op": "add_hit", "measureIndex": 1, "beat": 1.5, "broadVoice": "mid_drum"}
    assert validate_operation(hit)["broadVoice"] == "mid_drum"
    for bad in (
        {**note, "beat": 2.1},  # not a quarter-beat step
        {**note, "line": "piano"},  # not a score line kind
        {**note, "midiNote": 200},
        {**note, "durationBeats": 0},
        {**note, "target": {"noteId": "x"}},  # adds take no target
        {**hit, "beat": 1.125},  # drums use quarter-beat steps
        {**hit, "broadVoice": "cowbell"},
    ):
        with pytest.raises(CorrectionError):
            validate_operation(bad)


def test_an_added_note_joins_its_line_exports_and_can_be_corrected_and_undone(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        digest = score_file_digest(settings, job_id)
        response = add(client, job_id, 0, {
            "op": "add_note", "measureIndex": 1, "beat": 2, "durationBeats": 1, "midiNote": 40, "line": "bass",
        })
        assert response.status_code == 200, response.text
        added_id = response.json()["review"]["addedNotes"][0]
        assert added_id.startswith("added-")

        corrected = {note["id"]: note for note in notes_of(saved(client, job_id))}
        note = corrected[added_id]
        assert (note["noteName"], note["quantizedBeat"], note["sourceKind"], note["added"]) == ("E2", 6.0, "bass", True)
        assert note["tab"]["status"] == "assigned"  # fingered like the rest of the bass line
        assert added_id not in {n["id"] for n in notes_of(saved(client, job_id, "original"))}

        xml = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text
        original_xml = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml&view=original").text
        assert xml.count("<note") == original_xml.count("<note") + 1 or xml.count("<pitch>") > original_xml.count("<pitch>")

        # A later correction targets the added note by its identity.
        response = add(client, job_id, 1, {"op": "set_pitch", "target": {"noteId": added_id}, "midiNote": 41})
        assert response.status_code == 200, response.text
        assert {n["id"]: n["noteName"] for n in notes_of(saved(client, job_id))}[added_id] == "F2"
        for revision in (2, 3):
            assert client.post(f"/api/jobs/{job_id}/score/corrections/undo",
                               json={"expectedRevision": revision}).status_code == 200
        assert added_id not in {n["id"] for n in notes_of(saved(client, job_id))}
    assert score_file_digest(settings, job_id) == digest  # the prediction is untouched


def test_adding_to_a_missing_line_or_outside_the_bars_is_refused(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        for operation, reason in (
            ({"op": "add_note", "measureIndex": 0, "beat": 0, "durationBeats": 1, "midiNote": 60, "line": "mix_melody"},
             "line is not in this score"),
            ({"op": "add_note", "measureIndex": 9, "beat": 0, "durationBeats": 1, "midiNote": 60, "line": "bass"},
             "outside the saved score's bars"),
            ({"op": "add_hit", "measureIndex": 9, "beat": 0, "broadVoice": "low_drum"},
             "outside the saved score's bars"),
        ):
            response = add(client, job_id, 0, operation)
            assert response.status_code == 422 and reason in response.json()["detail"], response.text


def test_an_added_drum_hit_is_written_in_the_drum_part(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        before = len(hits_of(saved(client, job_id)))
        response = add(client, job_id, 0, {"op": "add_hit", "measureIndex": 1, "beat": 1.5, "broadVoice": "cymbal_like"})
        assert response.status_code == 200, response.text
        key = response.json()["review"]["addedHits"][0]
        hits = hits_of(saved(client, job_id))
        added = [hit for hit in hits if hit["rawKind"] == "added"]
        assert len(hits) == before + 1 and len(added) == 1 and key == f"{added[0]['eventId']}#0"
        assert (added[0]["broadVoice"], added[0]["quantizedBeat"], added[0]["notation"]) == ("cymbal_like", 5.5, "notated")
        assert len(hits_of(saved(client, job_id, "original"))) == before
        midi = client.get(f"/api/jobs/{job_id}/score/saved/download?format=midi").content
        assert midi != client.get(f"/api/jobs/{job_id}/score/saved/download?format=midi&view=original").content


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_scores_with_added_events_validate_against_musicxml_schema(tmp_path: Path):
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        add(client, job_id, 0, {"op": "add_hit", "measureIndex": 0, "beat": 0.5, "broadVoice": "mid_drum"})
        add(client, job_id, 1, {"op": "add_note", "measureIndex": 0, "beat": 1.25, "durationBeats": 0.75,
                                "midiNote": 72, "line": "full_mix"})
        xml = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").content
        assert schema.validate(etree.fromstring(xml)), schema.error_log


def test_edit_mode_offers_add_controls_and_sends_the_operation():
    detail = json.loads(json.dumps(EDIT_DETAIL))
    detail["percussion"] = {"voiceSource": "raw-hit-kinds", "voices": []}
    detail["measures"][0]["notes"][0]["sourceKind"] = "bass"
    result = _run_node(
        f"""
const requested=[];
t.setFetch(async (url, options={{}}) => {{requested.push({{url,method:options.method||"GET",body:options.body||null}});
  return {{ok:true,status:200,json:async()=>({json.dumps(detail)})}};}});
t.setDetail("edit", {json.dumps(detail)});
const toggle={{dataset:{{action:"score-edit-toggle",jobId:"edit",focusKey:"x"}},closest:()=>toggle}};
t.renderScore({json.dumps(EDIT_JOB)});
await t.getListener("#jobs","click")({{target:{{closest:()=>toggle}}}});
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{html}}));
"""
    )
    html = result["html"]
    assert "<legend>Add a note to bar 1</legend>" in html and ">Add note</button>" in html
    assert "<legend>Add a drum hit to bar 1</legend>" in html and ">Add hit</button>" in html
    assert 'placeholder="E2"' in html and '<option value="0.25">1.25</option>' in html
    assert '<option value="bass">Bass line (stem, or the lowest line of the mix)</option>' in html


def test_note_names_are_read_with_octaves():
    result = _run_node(
        """
console.log(JSON.stringify({names:["E2","F#4","Bb3","c4","H2","E"].map(t.midiFromName)}));
"""
    )
    assert result["names"] == [40, 66, 58, 60, None, None]
