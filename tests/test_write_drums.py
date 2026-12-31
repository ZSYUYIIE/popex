"""Drums can be written where none were heard (Cycle 361)."""

from __future__ import annotations

import json
from pathlib import Path

from app.score_corrections import apply_corrections, new_operation
from test_harmony_api import make_settings
from test_old_drafts import _draft
from test_roll_corrections import SONG, _roll
from test_score_corrections import add, build, client_for, hits_of, saved, score_file_digest
from test_score_percussion import _midi_channel_events, _musicxml_parts
from test_score_tablature import create_stem_job

KICK = {"op": "add_hit", "measureIndex": 0, "beat": 0.75, "broadVoice": "low_drum"}
DRUMLESS = json.dumps({**SONG, "percussion": {"voiceSource": "none", "gridUnit": "eighth", "voices": []}})


def test_a_score_without_drums_gets_a_drum_part_and_loses_it_with_undo(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        digest = score_file_digest(settings, job_id)
        url = f"/api/jobs/{job_id}/score/saved"
        plain = client.get(f"{url}/download?format=musicxml").text

        response = add(client, job_id, 0, KICK)
        assert response.status_code == 200, response.text
        detail = saved(client, job_id)
        assert [(hit["broadVoice"], hit["quantizedBeat"], hit["rawKind"]) for hit in hits_of(detail)] == [("low_drum", 0.75, "added")]
        assert detail["percussion"]["voiceSource"] == "musician" and detail["percussion"]["voices"][0]["hitCount"] == 1
        assert detail["layers"]["percussion"] == {
            "status": "included", "note": "No drums were heard; the drum part was written by the musician."}
        assert "drums" in {part["id"] for part in detail["exportParts"]}

        written = client.get(f"{url}/download?format=musicxml").text
        assert len(_musicxml_parts(written)) == len(_musicxml_parts(plain)) + 1 and "<unpitched>" in written
        midi = client.get(f"{url}/download?format=midi").content
        assert len([event for event in _midi_channel_events(midi) if event[1] == 0x99]) == 1

        original = saved(client, job_id, "original")
        assert hits_of(original) == [] and original["percussion"]["voiceSource"] == "none"
        undone = client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 1})
        assert undone.status_code == 200
        assert saved(client, job_id)["layers"]["percussion"]["status"] == "omitted"
        assert client.get(f"{url}/download?format=musicxml").text == plain
    assert score_file_digest(settings, job_id) == digest


def test_a_hit_can_be_added_after_the_last_one_is_deleted() -> None:
    draft = _draft(27)
    hits = [hit for measure in draft["measures"] for hit in measure["percussionHits"]]
    assert hits
    gone = [new_operation({"op": "delete_hit", "target": {"eventId": hit["eventId"], "hitIndex": hit["hitIndex"]}}) for hit in hits]
    empty, _report = apply_corrections(draft, gone)
    assert empty["percussion"]["voiceSource"] == "none" and empty["layers"]["percussion"]["status"] == "omitted"
    again, report = apply_corrections(draft, [*gone, new_operation(KICK)])
    assert again["counts"]["percussionHits"] == 1 and not report["notApplicable"]
    # Drums were heard in this one, so nobody claims that there were none.
    assert again["percussion"]["voiceSource"] == draft["percussion"]["voiceSource"]
    assert again["layers"]["percussion"] == draft["layers"]["percussion"]


def test_only_a_score_from_before_drum_notation_refuses_a_hit() -> None:
    draft = _draft(1)
    corrected, report = apply_corrections(draft, [new_operation({**KICK, "beat": 0.5})])
    assert "draft it again" in report["notApplicable"][0]["reason"]
    assert corrected["measures"] == draft["measures"]


def test_the_roll_shows_an_empty_drum_lane_only_where_hits_can_be_added() -> None:
    result = _roll(f"const bare={DRUMLESS};" + """
const draw=detail=>{t.setDetail("s",detail);return t.renderScore(job)};
const drummed=JSON.parse(JSON.stringify(bare));drummed.percussion.voiceSource="musician";
drummed.measures[1].percussionHits=[{eventId:"added-1",hitIndex:0,rawKind:"added",broadVoice:"low_drum",quantizedBeat:4,notation:"notated"}];
const {corrections,...plain}=bare;
console.log(JSON.stringify({bare:draw(bare),drummed:draw(drummed),fixed:draw(plain),old:draw(song)}));
""")
    assert "Press here to write drums" in result["bare"] and 'data-drums=""' not in result["bare"]
    assert "Press here to write drums" not in result["drummed"] and 'data-drums=""' not in result["drummed"]
    # A score that cannot be corrected, or cannot hold drums, has no lane to press.
    assert 'data-drums=""' in result["fixed"] and 'data-drums=""' in result["old"]


def test_drums_are_written_with_the_keyboard() -> None:
    result = _roll(f"let now={DRUMLESS};" + """
document.getElementById=()=>null;document.querySelector=()=>null;const sent=[];t.setDetail("s",now);
t.setFetch(async(url,options={})=>{if(options.method==="POST"){const {operation}=JSON.parse(options.body);sent.push(operation);now=JSON.parse(JSON.stringify(now));now.corrections.revision++;
  (now.measures[operation.measureIndex].percussionHits??=[]).push({eventId:`added-${sent.length}`,hitIndex:0,rawKind:"added",broadVoice:operation.broadVoice,quantizedBeat:operation.measureIndex*4+operation.beat,notation:"notated"})}
  return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:now,text:async()=>""}});
R.setJobs([{...job,score:{...job.score,detailsUrl:"/api/jobs/s/score/saved"}}]);
const target={dataset:{jobId:"s"},classList:{contains:name=>name==="roll-scroll"}},press=async key=>{R.keyRoll({key,target,preventDefault(){}});for(let turn=0;turn<30;turn++)await new Promise(done=>setImmediate(done))};
for(const key of ["d","Enter","n","Enter","n","ArrowRight","Enter","n","Enter","n","Enter"])await press(key);
console.log(JSON.stringify(sent.map(({op,measureIndex,beat,broadVoice})=>[op,measureIndex,beat,broadVoice])));
""")
    # An arrow moves the proposed hit. Bar 1 has two beats, so the last one stands in bar 2.
    assert result == [["add_hit", 0, 0, "low_drum"], ["add_hit", 0, 0.5, "low_drum"], ["add_hit", 0, 1.25, "low_drum"], ["add_hit", 0, 1.75, "low_drum"], ["add_hit", 1, 0.25, "low_drum"]]
