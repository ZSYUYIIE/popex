"""6/8 scores from before mid-bar chord changes in 6/8 are offered a redraft (cycle 62)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.score_pipeline import score_outdated_reason, score_time_signature
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings


def test_the_written_time_signature_comes_from_the_score_timing():
    assert score_time_signature({"timing": {"beatsPerMeasure": 3, "compound": True}}) == "6/8"
    assert score_time_signature({"timing": {"beatsPerMeasure": 3, "compound": False}}) == "3/4"
    assert score_time_signature({"timing": {"beatsPerMeasure": 4}}) == "4/4"  # schemas before 6/8
    for bad in ({}, {"timing": None}, {"timing": {"beatsPerMeasure": 0}}, {"timing": {"beatsPerMeasure": True}}):
        assert score_time_signature(bad) is None


def test_only_older_six_eight_scores_with_harmony_are_out_of_date():
    record = {
        "score_version": "score-pipeline-v19",
        "score_time_signature": "6/8",
        "harmony_status": "completed",
        "score_chord_symbol_count": 4,
        "score_note_count": 10,
        "score_measure_count": 8,
    }
    assert score_outdated_reason(record) == "compound-chords"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v16"}) == "compound-chords"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v20"}) == "beat-chords"
    assert score_outdated_reason({**record, "score_time_signature": "3/4"}) == "beat-chords"  # not compound-chords
    assert score_outdated_reason({**record, "score_time_signature": None}) == "beat-chords"
    assert score_outdated_reason({**record, "harmony_status": "failed"}) == "key-signature-notes"  # not compound-chords


def _draft(client, job_id):
    assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    return client.get(f"/api/jobs/{job_id}").json()


def _six_eight_job(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        job = _draft(client, job_id)
        assert db.get_job(settings.database_path, job_id)["score_time_signature"] in ("3/4", "4/4")
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "6/8"}).status_code == 200
        job = _draft(client, job_id)
    assert job["score"]["status"] == "completed" and job["score"]["stale"] is False
    assert "score_time_signature" not in json.dumps(job)  # stays internal
    return settings, job_id


def test_a_saved_score_records_its_time_signature(tmp_path: Path):
    settings, job_id = _six_eight_job(tmp_path)
    assert db.get_job(settings.database_path, job_id)["score_time_signature"] == "6/8"


def test_scores_saved_before_are_filled_in_at_startup_and_flagged(tmp_path: Path):
    settings, job_id = _six_eight_job(tmp_path)
    # As saved by score-pipeline-v19, before the time signature was recorded.
    pointer = db.get_job(settings.database_path, job_id)["score_artifact_file_name"]
    path = settings.exports_dir / job_id / pointer
    saved_file = json.loads(path.read_text(encoding="utf-8"))
    saved_file["pipelineVersion"] = "score-pipeline-v19"
    path.write_text(json.dumps(saved_file), encoding="utf-8")
    db.update_job(
        settings.database_path, job_id, score_version="score-pipeline-v19", score_time_signature=None
    )
    updated_at = db.get_job(settings.database_path, job_id)["updated_at"]
    with TestClient(create_app(settings)) as client:
        job = client.get(f"/api/jobs/{job_id}").json()
        record = db.get_job(settings.database_path, job_id)
        assert record["score_time_signature"] == "6/8"
        assert record["updated_at"] == updated_at  # the recording did not change
        assert (job["score"]["stale"], job["score"]["staleReason"]) == (True, "compound-chords")
        saved = client.get(f"/api/jobs/{job_id}/score/saved?includeMeasures=false").json()
        assert any("second dotted quarter" in warning for warning in saved["warnings"])
        job = _draft(client, job_id)
    assert job["score"]["stale"] is False
    assert db.get_job(settings.database_path, job_id)["score_version"] == "score-pipeline-v56"


def test_an_unreadable_score_file_does_not_stop_startup(tmp_path: Path, monkeypatch):
    settings, job_id = _six_eight_job(tmp_path)
    db.update_job(settings.database_path, job_id, score_time_signature=None)

    def broken(*_args, **_kwargs):
        raise OSError("disk trouble")

    monkeypatch.setattr("app.main.load_score_artifact", broken)
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/health").status_code == 200
    assert db.get_job(settings.database_path, job_id)["score_time_signature"] is None


def test_an_unknown_saved_time_signature_is_cleared_and_read_again(tmp_path: Path):
    settings, job_id = _six_eight_job(tmp_path)
    db.update_job(settings.database_path, job_id, score_time_signature="7/7")
    with TestClient(create_app(settings)):
        pass
    assert db.get_job(settings.database_path, job_id)["score_time_signature"] == "6/8"


def test_completion_refuses_an_unknown_time_signature(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    with pytest.raises(ValueError):
        db.record_score_time_signature(settings.database_path, job_id, "x", "5/5")


def test_the_page_explains_the_six_eight_redraft():
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"compound-chords"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "before a 6/8 bar could change chord on its second dotted quarter" in result["stale"]
