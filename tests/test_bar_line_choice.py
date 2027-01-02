"""A musician can move the bar lines when beat 1 is in the wrong place (Cycle 96)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import audio_chords_file_name
from app.beat_grid import BeatGrid, compound_bars_from
from app.main import create_app
from app.score_api import chord_grid_is_current, chord_grid_version, score_beat_grid, score_compound
from app.score_pipeline import score_outdated_reason
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_sources import (
    current_score_fingerprint,
    score_source_fingerprint,
    stored_bar_line_request,
    validate_bar_line_request,
)
from test_audio_chords_pipeline import write_analysis_audio
from test_bar_start import AM, BEAT, C, F, FIRST, G, build, chords, drums, starts_on
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings


def test_the_choice_is_automatic_or_a_moment() -> None:
    assert validate_bar_line_request(None) is None
    assert validate_bar_line_request(0) == 0.0 and validate_bar_line_request(12.34567) == 12.346
    for bad in (-0.1, "3", True, float("nan"), float("inf"), 1e9):
        with pytest.raises(ValueError):
            validate_bar_line_request(bad)
    assert stored_bar_line_request({"score_bar_line_request": "x"}) is None


@pytest.mark.parametrize("beat", range(4))
@pytest.mark.parametrize("bar", [0, 5, 14])
def test_bars_start_on_the_beat_nearest_to_the_chosen_moment(beat: int, bar: int) -> None:
    evidence = {"drum_hits": drums(0), "notes": chords((C, AM, F, G), first_beat=0)}
    moment = FIRST + (bar * 4 + beat) * BEAT + 0.1  # a little off is fine
    grid = build(**evidence, bar_line_seconds=moment)
    assert starts_on(grid, beat)
    assert grid.bar_phase_source == "musician" and grid.bar_phase_confidence == 1.0


def test_the_chord_grid_version_carries_the_bar_line() -> None:
    assert chord_grid_version(None, None, 12.5) == "beat-grid-v90+b12.500"
    assert chord_grid_version("4/4", 90, 12.5) == "beat-grid-v90+m44+t90+b12.500"
    assert chord_grid_is_current("beat-grid-v90+b12.500", None, None, 12.5)
    assert not chord_grid_is_current("beat-grid-v90", None, None, 12.5)
    assert not chord_grid_is_current("beat-grid-v90+b12.500", None, None, None)


def _document(settings, job_id):
    record = db.get_job(settings.database_path, job_id)
    return record, load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])


def _draft(client, job_id):
    assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    return client.get(f"/api/jobs/{job_id}").json()


def _bar_starts(document) -> list[float]:
    return [measure["startSeconds"] for measure in document["measures"]]


def test_moving_the_bar_lines_redrafts_bars_and_chords(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)  # 120 beats per minute
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/bar-lines"
        assert client.get(url).json() == {"set": False, "moves": [], "eighthsPerBeat": 2, "settingsUrl": url}  # nothing drafted yet
        job = _draft(client, job_id)
        # Without a beat to follow there is nothing to move the bars to, and the app says what helps.
        refused = client.put(url, json={"moveBeats": 1})
        assert refused.status_code == 409 and "Set the tempo" in refused.json()["detail"]
        client.put(f"/api/jobs/{job_id}/score/tempo", json={"tempo": 120})
        job = _draft(client, job_id)
        count = int(job["score"]["timeSignature"].split("/")[0]) if job["score"].get("timeSignature") else 4
        assert job["score"]["barLineChoice"]["moves"] == list(range(1, count))
        record, before = _document(settings, job_id)
        fingerprint = current_score_fingerprint(record)

        response = client.put(url, json={"moveBeats": 1})
        assert response.status_code == 200 and response.json()["set"] is True
        assert current_score_fingerprint(db.get_job(settings.database_path, job_id)) != fingerprint
        assert client.get(f"/api/jobs/{job_id}").json()["score"]["stale"] is True
        # Asked again before drafting, it still counts from the bars on screen.
        client.put(url, json={"moveBeats": 1})

        job = _draft(client, job_id)
        steps = {step["key"]: step["outcome"] for step in job["draft"]["progress"]["steps"]}
        assert steps["harmonize"] == "ran"  # chords are heard again on the new bars
        record, after = _document(settings, job_id)
        beat = 60 / after["timing"]["tempoBpm"]
        middle = _bar_starts(before)[len(before["measures"]) // 2]
        assert min(abs(start - (middle + beat)) for start in _bar_starts(after)) < 0.06
        assert after["timing"]["beatGrid"]["barPhaseSource"] == "musician"
        assert after["sources"]["barLine"] == record["score_bar_line_request"]
        assert any("Bars start where you set the bar line" in warning for warning in after["warnings"])
        heard = json.loads(
            (settings.exports_dir / job_id / audio_chords_file_name(record["harmonized_at"])).read_text(encoding="utf-8")
        )
        assert "+b" in heard["gridVersion"]

        assert client.put(url, json={"moveBeats": None}).json()["set"] is False
        _draft(client, job_id)
        assert _bar_starts(_document(settings, job_id)[1]) == pytest.approx(_bar_starts(before))


def test_bad_moves_and_busy_scores_are_refused(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/bar-lines"
        assert client.put(url, json={"moveBeats": 1}).status_code == 404  # no score to move
        _draft(client, job_id)
        for bad in ({"moveBeats": 0}, {"moveBeats": 9}, {"moveBeats": -1}, {"moveBeats": "1"}, {"moveBeats": 1.5}, {}):
            assert client.put(url, json=bad).status_code == 422
        assert client.get(f"/api/jobs/{'0' * 32}/score/bar-lines").status_code == 404
        assert client.put(f"/api/jobs/{'0' * 32}/score/bar-lines", json={"moveBeats": None}).status_code == 404
        for signature, moves in (("6/8", [1]), ("12/8", [1, 2, 3])):  # in beats of three eighths
            db.update_job(settings.database_path, job_id, score_time_signature=signature)
            choice = client.get(url).json()
            assert (choice["moves"], choice["eighthsPerBeat"]) == (moves, 3)
            assert client.put(url, json={"moveBeats": len(moves) + 1}).status_code == 422
            # A single bar of 6/8 or 12/8 cannot be made shorter.
            assert client.get(url.replace("bar-lines", "short-bars")).json()["beats"] == []
        db.update_job(settings.database_path, job_id, score_time_signature="4/4", score_status="processing")
        assert client.put(url, json={"moveBeats": None}).status_code == 409


def test_saved_scores_accept_a_musicians_bar_line_from_schema_20(tmp_path: Path) -> None:
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    assert document["schemaVersion"] == 28
    chosen = copy.deepcopy(document)
    chosen["sources"]["barLine"] = 12.5
    chosen["sourceFingerprint"] = score_source_fingerprint(chosen["sources"])
    if chosen["timing"]["beatGrid"] is not None:
        chosen["timing"]["beatGrid"].update(barPhaseSource="musician", barPhaseConfidence=1.0)
    validate_score_artifact(chosen)
    if chosen["timing"]["beatGrid"] is not None:
        with pytest.raises(ScoreArtifactValidationError, match="barPhaseSource"):
            validate_score_artifact({**chosen, "schemaVersion": 19})
    for bad in (None, -1, "12"):
        tampered = copy.deepcopy(chosen)
        tampered["sources"]["barLine"] = bad
        tampered["sourceFingerprint"] = score_source_fingerprint(tampered["sources"])
        with pytest.raises(ScoreArtifactValidationError, match="sources.barLine"):
            validate_score_artifact(tampered)


def test_the_message_says_what_a_choice_does() -> None:
    job = {"id": "done", "title": "Song", "status": "completed", "preparation": {"status": "completed"}, "analysis": {"status": "completed"},
           "transcription": {"status": "completed"}, "score": {**SUMMARY, "stale": False}}
    stale = {**job, "score": {**job["score"], "stale": True}}
    result = _run_node(f"""
const jobs=[{json.dumps(job)}],said=()=>t.getElement("#jobs-message").textContent;let changed=false;
t.setFetch(async(url,options)=>{{if(options?.method==="PUT")changed=true;return {{ok:true,status:200,json:async()=>url.includes("/score")?{json.dumps(DETAIL)}:changed?[{json.dumps(stale)}]:jobs}}}});
await t.loadJobs();
const button={{dataset:{{action:"move-bars",beats:"2",place:"beat 3",jobId:"done",settingsUrl:"/api/jobs/done/score/bar-lines"}},closest(selector){{return selector==="button[data-action]"?this:null}}}};
await t.getListener("#jobs","click")({{target:button}});const chosen=said();
changed=false;await t.loadJobs();t.getElement("#jobs-message").textContent="";changed=true;await t.loadJobs();
console.log(JSON.stringify({{chosen,elsewhere:said()}}));
""")
    assert result["chosen"] == "The bars will start on 1 instead of beat 3. Draft again to apply it."
    assert result["elsewhere"] == "Song: Score out of date."  # changed in another window


def test_the_control_moves_and_resets_the_bar_lines() -> None:
    choice = {"set": True, "moves": [1, 2, 3], "settingsUrl": "/api/jobs/done/score/bar-lines"}
    result = _run_node(
        f"""
t.setDetail("done", {json.dumps(DETAIL)});
const show=choice=>t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)}, barLineChoice:choice}}}});
const sent=[], button=(action,beats)=>({{dataset:{{action,beats,jobId:"done",settingsUrl:"/api/jobs/done/score/bar-lines"}},closest(selector){{return selector==="button[data-action]"?this:null}}}});
t.setFetch(async(url,options)=>{{if(options?.method==="PUT")sent.push([url,options.body]);return {{ok:true,status:200,json:async()=>[]}}}});
const click=t.getListener("#jobs","click");
await click({{target:button("move-bars","2")}});
await click({{target:button("detect-bars")}});
console.log(JSON.stringify({{set:show({json.dumps(choice)}),auto:show({json.dumps({**choice, "set": False})}),
  none:show({json.dumps({**choice, "set": False, "moves": []})}),
  twelve:show({json.dumps({**choice, "eighthsPerBeat": 3})}),six:show({json.dumps({**choice, "moves": [1], "eighthsPerBeat": 3})}),
  two:show({json.dumps({**choice, "moves": [1]})}),sent}}));
"""
    )
    # The high click on beat 2 is three beats before the next beat 1.
    assert all(f'data-beats="{beats}" data-place="beat {place}"' in result["set"] for beats, place in ((3, 2), (2, 3), (1, 4)))
    assert result["set"].index(">beat 2<") < result["set"].index(">beat 3<") < result["set"].index(">beat 4<")
    assert "You moved them" in result["set"]
    assert 'data-action="detect-bars"' in result["set"] and 'data-action="detect-bars"' not in result["auto"]
    assert "bar-line-choice" not in result["none"]
    # Beats of 6/8 and 12/8 are named by their eighths, which everyone counts alike.
    assert all(f'data-beats="{beats}" data-place="{place}"' in result["twelve"] for beats, place in ((3, 4), (2, 7), (1, 10)))
    assert 'data-beats="1" data-place="4"' in result["six"]
    assert 'data-beats="1" data-place="beat 2"' in result["two"]
    assert result["sent"] == [
        ["/api/jobs/done/score/bar-lines", '{"moveBeats":2}'],
        ["/api/jobs/done/score/bar-lines", '{"moveBeats":null}'],
    ]


@pytest.mark.parametrize("compound", [False, True])
def test_an_unconfirmed_bar_start_says_what_to_do(compound: bool) -> None:
    from types import SimpleNamespace

    from app.score_api import score_evidence_warnings

    evidence = {
        "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
        "beatGrid": SimpleNamespace(tempo_bpm=90.0, mode="steady", bar_phase_source="none", lead_in_beats=0),
        "beatsHalved": False, "percussionEventCount": 0, "beatsPerMeasure": 3 if compound else 4, "compound": compound,
    }
    [warning] = [item for item in score_evidence_warnings({"warnings": []}, evidence) if "could not be confirmed" in item]
    assert "move the bar lines" in warning


def test_scores_whose_bars_could_go_back_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-" + "v42", "score_note_count": 40, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v31", "separation_status": "completed", "score_bar_line_request": 12.5,
    }
    assert score_outdated_reason(record) == "moved-bars"
    assert score_outdated_reason({**record, "score_bar_line_request": None}) != "moved-bars"
    assert score_outdated_reason({**record, "percussion_event_count": 90}) != "moved-bars"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v76"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"moved-bars"}}}})}}));
""")["html"]
    assert "Draft it again so that all of them move" in page


def _compound_grid(bars: int = 6, meter: int = 3) -> BeatGrid:
    return BeatGrid(
        [index * 0.5 for index in range(bars * meter + 1)], meter=meter, mode="steady", tempo_bpm=120.0, bar_phase_source="drums",
        bar_phase_confidence=0.8, onset_shift_seconds=0.0, tracked_beats=bars * meter + 1,
    )


@pytest.mark.parametrize(("meter", "beats"), [(3, 1), (6, 1), (6, 2), (6, 3)])
def test_compound_bars_move_by_dotted_quarters(meter: int, beats: int) -> None:
    grid = _compound_grid(meter=meter)
    line = 2 * meter * 0.5 + beats * 0.75  # a dotted quarter lasts 0.75 seconds
    moved = compound_bars_from(grid, line + 0.05)
    lines = moved.times[::meter]
    assert min(abs(time - line) for time in lines) < 1e-9
    assert (len(moved.times) - 1) % meter == 0 and lines[0] <= 0.0 and lines[-1] >= grid.times[-1]
    assert moved.meter == meter and moved.bar_phase_source == "musician" and moved.tempo_bpm == grid.tempo_bpm
    again = compound_bars_from(moved, line + 3 * meter)  # every bar line is as good as the next
    assert again.times[meter] - again.times[0] == pytest.approx(meter * 0.5)
    assert compound_bars_from(grid, 0.0).times[-1] == grid.times[-1]


def test_bar_1_of_moved_bars_is_where_the_music_starts() -> None:
    grid = _compound_grid(bars=8)
    assert compound_bars_from(grid, 0.75).times[0] == pytest.approx(-0.75)
    assert compound_bars_from(grid, 0.75, music_start=4.0).times[0] == pytest.approx(3.75)


def test_twelve_eight_and_six_eight_follow_the_bar_line() -> None:
    beats = [index * 0.5 for index in range(60)]
    raw = {"percussionEvents": [], "pitchedNoteEvents": []}
    for request, meter in (("6/8", 3), ("12/8", 6)):
        analysis = {"timing": {"beatsSeconds": beats, "tempoSource": "musician", "barLineSeconds": 3.75}}
        compound = score_compound(analysis, raw, beats_per_measure=meter, meter_source="musician", request=request)
        grid = score_beat_grid(analysis, raw, beats_per_measure=meter, compound=compound)
        assert compound == "quarter" and grid.bar_phase_source == "musician"
        assert min(abs(time - 3.75) for time in grid.times[::meter]) < 0.02
