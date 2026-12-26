"""A musician can set the tempo, and the beat is followed again at it (Cycle 88)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import re

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import audio_chords_file_name
from app.beat_grid import beats_on_the_snare
from app.chosen_tempo import ChosenTempoError, chosen_timing, quarter_tempo
from app.main import create_app
from app.score_api import chord_grid_is_current, chord_grid_version, score_beat_grid, score_compound
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_sources import current_score_fingerprint, score_source_fingerprint, stored_tempo_request, validate_tempo_request
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings


def test_the_choice_is_automatic_or_a_whole_tempo() -> None:
    assert validate_tempo_request(None) is None
    assert [validate_tempo_request(value) for value in (30, 100, 300)] == [30, 100, 300]
    for bad in (29, 301, 100.0, "100", True):
        with pytest.raises(ValueError):
            validate_tempo_request(bad)
    assert stored_tempo_request({"score_tempo_request": 7}) is None  # unreadable is automatic


def test_a_six_eight_tempo_counts_dotted_quarters() -> None:
    assert quarter_tempo({"score_tempo_request": 80}) == 80
    assert quarter_tempo({"score_tempo_request": 80, "score_meter_request": "3/4"}) == 80
    assert quarter_tempo({"score_tempo_request": 80, "score_meter_request": "6/8"}) == 120
    assert quarter_tempo({"score_tempo_request": 60, "score_meter_request": "12/8"}) == 90
    assert quarter_tempo({"score_meter_request": "6/8"}) is None


@pytest.mark.parametrize("typed", [60, 58, 62])
def test_the_beat_is_followed_at_the_chosen_tempo(tmp_path: Path, typed: int) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)  # 120 beats per minute
    tracked = {"tempoBpm": 120.0, "beatsSeconds": [0.0, 0.5]}
    assert chosen_timing(job_id, settings, {}, tracked) == tracked
    timing = chosen_timing(job_id, settings, {"score_tempo_request": typed}, tracked)
    assert timing["tempoSource"] == "musician"
    steps = np.diff(timing["beatsSeconds"])
    assert np.median(steps) == pytest.approx(1.0, abs=0.03)  # every other beat, although 58 or 62 was typed


def test_a_missing_recording_is_said_plainly(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    with pytest.raises(ChosenTempoError, match="Prepare it again"):
        chosen_timing(create_job(settings), settings, {"score_tempo_request": 90}, {})


def test_beats_between_the_snares_move_onto_them() -> None:
    beats = [index * 0.6 for index in range(33)]
    offbeat = [(0.3 + index * 1.2, "mid") for index in range(12)]
    moved = beats_on_the_snare(beats, drum_hits=offbeat)
    assert moved is not None and moved[0] == pytest.approx(0.3) and len(moved) == 32
    assert beats_on_the_snare(beats, drum_hits=[(second + 0.3, voice) for second, voice in offbeat]) is None
    assert beats_on_the_snare(beats, drum_hits=offbeat[:7]) is None  # too few to tell
    assert beats_on_the_snare(beats, drum_hits=[(second, "low") for second, _voice in offbeat]) is None


def test_a_chosen_tempo_settles_what_a_quarter_note_is() -> None:
    timing = {"tempoSource": "musician", "beatsSeconds": [index * 0.4 for index in range(48)]}
    raw = {"percussionEvents": [], "pitchedNoteEvents": []}
    ask = {"beats_per_measure": 3, "meter_source": "musician", "request": "6/8"}
    assert score_compound({"timing": {**timing, "dottedBeat": True}}, raw, **ask) == "quarter"
    assert score_compound({"timing": timing}, raw, beats_per_measure=3, meter_source="drums-and-bass") is None


def test_the_chord_grid_version_carries_the_tempo() -> None:
    assert chord_grid_version(None, 100) == "beat-grid-v25+t100"
    assert chord_grid_version("6/8", 80) == "beat-grid-v25+m68+t80"
    assert chord_grid_version(None, 100, tracked=False) == "constant+t100"
    assert chord_grid_is_current("beat-grid-v25+t100", None, 100)
    assert not chord_grid_is_current("beat-grid-v25", None, 100)
    assert not chord_grid_is_current("beat-grid-v25+t100", None, None)


def _draft(client, job_id):
    assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    return client.get(f"/api/jobs/{job_id}").json()


def test_choosing_a_tempo_redrafts_bars_and_chords(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    analysis_path = settings.exports_dir / job_id / "analysis" / "audio-analysis.json"
    saved_analysis = analysis_path.read_bytes()
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/tempo"
        assert client.get(url).json()["tempo"] is None
        job = _draft(client, job_id)
        assert job["score"]["tempoChoice"]["tempo"] is None
        before = current_score_fingerprint(db.get_job(settings.database_path, job_id))

        response = client.put(url, json={"tempo": 60})
        assert response.status_code == 200 and response.json()["tempo"] == 60
        assert current_score_fingerprint(db.get_job(settings.database_path, job_id)) != before
        assert client.get(f"/api/jobs/{job_id}").json()["score"]["stale"] is True

        job = _draft(client, job_id)
        steps = {step["key"]: step["outcome"] for step in job["draft"]["progress"]["steps"]}
        assert steps["harmonize"] == "ran"  # chords are heard again on the new beats
        record = db.get_job(settings.database_path, job_id)
        document = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
        assert document["timing"]["tempoBpm"] == pytest.approx(60, abs=1.5)
        assert document["sources"]["tempo"] == 60
        assert any("tempo you chose (60 per minute)" in warning for warning in document["warnings"])
        heard = json.loads(
            (settings.exports_dir / job_id / audio_chords_file_name(record["harmonized_at"])).read_text(encoding="utf-8")
        )
        assert heard["gridVersion"] in ("beat-grid-v25+t60", "constant+t60")
        assert analysis_path.read_bytes() == saved_analysis  # the evidence itself is untouched

        assert client.put(url, json={"tempo": None}).json()["tempo"] is None
        assert db.get_job(settings.database_path, job_id)["score_tempo_request"] is None


def test_a_tempo_set_on_a_six_eight_score_keeps_six_eight(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    db.update_job(settings.database_path, job_id, score_time_signature="6/8")
    assert db.set_score_tempo_request(settings.database_path, job_id, 56) == "saved"
    record = db.get_job(settings.database_path, job_id)
    assert (record["score_tempo_request"], record["score_meter_request"]) == (56, "6/8")
    db.set_score_tempo_request(settings.database_path, job_id, None)
    assert db.get_job(settings.database_path, job_id)["score_meter_request"] == "6/8"


def test_bad_choices_and_busy_scores_are_refused(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/tempo"
        for bad in ({"tempo": 20}, {"tempo": 301}, {"tempo": "fast"}, {"tempo": 99.5}, {"tempo": True}, {}, {"tempo": 90, "extra": 1}):
            assert client.put(url, json=bad).status_code == 422
        assert client.put(f"/api/jobs/{'0' * 32}/score/tempo", json={"tempo": 90}).status_code == 404
        assert client.get(f"/api/jobs/{'0' * 32}/score/tempo").status_code == 404
        db.update_job(settings.database_path, job_id, score_status="processing")
        assert client.put(url, json={"tempo": 90}).status_code == 409


def test_saved_scores_check_the_tempo_they_record(tmp_path: Path) -> None:
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    chosen = copy.deepcopy(document)
    for tempo in (100, 30):
        chosen["sources"]["tempo"] = tempo
        chosen["sourceFingerprint"] = score_source_fingerprint(chosen["sources"])
        validate_score_artifact(chosen)
    for bad in (None, 20, "100"):
        chosen["sources"]["tempo"] = bad
        chosen["sourceFingerprint"] = score_source_fingerprint(chosen["sources"])
        with pytest.raises(ScoreArtifactValidationError, match="sources.tempo"):
            validate_score_artifact(chosen)


def test_the_tempo_control_can_be_typed_tapped_and_cleared() -> None:
    choice = {"tempo": 100, "minimum": 30, "maximum": 300, "settingsUrl": "/api/jobs/done/score/tempo"}
    detected = {**SUMMARY, "tempoChoice": {**choice, "tempo": None}}
    result = _run_node(
        f"""
t.setDetail("done", {json.dumps(DETAIL)});
const show=score=>t.renderScore({{id:"done",score}});
const input={{value:""}}, sent=[];
const button=(action)=>({{dataset:{{action,jobId:"done",settingsUrl:"/api/jobs/done/score/tempo"}},textContent:"",
  closest(selector){{return selector==="button[data-action]"?this:selector===".tempo-choice"?{{querySelector:()=>input}}:null}}}});
const click=t.getListener("#jobs","click"), tap=button("tap-tempo");
for(const at of [1000,9000,9600,10200])await click({{target:tap,timeStamp:at}});
const three=input.value, label=tap.textContent;
await click({{target:tap,timeStamp:10790}});
const four=input.value;
t.setFetch(async(url,options)=>{{if(options?.method==="PUT")sent.push([url,options.body]);return {{ok:true,status:200,json:async()=>[]}}}});
await click({{target:button("set-tempo")}});
input.value="12";input.focus=()=>{{}};await click({{target:button("set-tempo")}});
await click({{target:button("detect-tempo")}});
console.log(JSON.stringify({{set:show({json.dumps({**SUMMARY, "tempoChoice": choice})}),auto:show({json.dumps(detected)}),
  busy:show({json.dumps({**detected, "status": "processing"})}),three,label,four,sent}}));
"""
    )
    assert '<label class="visually-hidden" for="tempo-done">Tempo</label>' in result["set"] and 'value="100"' in result["set"]
    assert "Detect again" in result["set"] and "Detect again" not in result["auto"]
    assert "set-tempo" in result["auto"] and "set-tempo" not in result["busy"]
    # The first tap was long before the others, so counting started over.
    assert result["three"] == "" and result["label"] == "Keep tapping (3)" and result["four"] == "101"
    assert result["sent"] == [["/api/jobs/done/score/tempo", '{"tempo":101}'], ["/api/jobs/done/score/tempo", '{"tempo":null}']]


def _factors(timing: dict, **choice) -> list[tuple[str, str]]:
    summary = {**SUMMARY, "tempoChoice": {"tempo": None, "settingsUrl": "/api/jobs/done/score/tempo", **choice}}
    html = _run_node(f"""
t.setDetail("done",{json.dumps({**DETAIL, "timing": {**DETAIL["timing"], **timing}})});
console.log(JSON.stringify({{html:t.renderScore({{id:"done",score:{json.dumps(summary)}}})}}));
""")["html"]
    return re.findall(r'data-action="set-tempo" data-tempo="(\d+)"[^>]*>([^<]*)</button>', html)


def test_twice_and_half_as_fast_are_one_click_away() -> None:
    assert _factors({"tempoBpm": 98.6}) == [("197", "Twice as fast, 197"), ("49", "Half as fast, 49")]
    assert _factors({"tempoBpm": 170.0}) == [("85", "Half as fast, 85")]  # 340 is no tempo
    assert _factors({"tempoBpm": 50.0}) == [("100", "Twice as fast, 100")]
    assert _factors({"tempoBpm": 98.6}, tempo=99) != []
    # A choice the draft does not follow yet would be doubled twice.
    assert _factors({"tempoBpm": 98.6}, tempo=197) == []
    assert _factors({"tempoBpm": 98.6}, tappedBeats=40) == []
    assert _factors({"tempoBpm": 120.0, "beatsPerMeasure": 3, "compound": True}) == []


def test_one_click_saves_the_tempo_without_typing() -> None:
    sent = _run_node("""
const sent=[],input={value:"",focus(){}};
const button={dataset:{action:"set-tempo",tempo:"197",jobId:"done",settingsUrl:"/api/jobs/done/score/tempo"},textContent:"",
  closest(selector){return selector==="button[data-action]"?this:selector===".tempo-choice"?{querySelector:()=>input}:null}};
t.setFetch(async(url,options)=>{if(options?.method==="PUT")sent.push([url,options.body]);return {ok:true,status:200,json:async()=>[]}});
await t.getListener("#jobs","click")({target:button});
console.log(JSON.stringify({sent}));
""")["sent"]
    assert sent == [["/api/jobs/done/score/tempo", '{"tempo":197}']]


def test_a_groove_counted_at_half_its_speed_is_drafted_right_after_the_click() -> None:
    from test_groove_bars import _recording

    analysis, raw = _recording("plain", per_beat=1, beat_seconds=60 / 176)
    slow = {**analysis["timing"], "beatsSeconds": analysis["timing"]["beatsSeconds"][1::2], "tempoBpm": 88}  # on beats 2 and 4
    drafted = score_beat_grid({"timing": slow}, raw, beats_per_measure=4)
    assert drafted.tempo_bpm == pytest.approx(88, abs=1)
    chosen = {**analysis["timing"], "tempoSource": "musician"}  # the beat followed at 176
    grid = score_beat_grid({"timing": chosen}, raw, beats_per_measure=4)
    assert grid.tempo_bpm == pytest.approx(176, abs=1)
    first_bar_line = grid.beat_at(0.4 + 16 * 60 / 176) % 4
    assert min(first_bar_line, 4 - first_bar_line) < 0.1
