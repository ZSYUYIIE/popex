"""A musician can set the time signature a recording is drafted in (cycle 60)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import audio_chords_file_name
from app.main import create_app
from app.score_api import chord_grid_version, score_compound, score_meter
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_sources import current_score_fingerprint, stored_meter_request, validate_meter_request
from test_audio_chords_pipeline import write_analysis_audio
from test_harmony_api import create_job, make_settings


def test_the_choice_is_automatic_or_one_of_the_listed_time_signatures():
    assert validate_meter_request("auto") is None and validate_meter_request(None) is None
    for value in ("2/4", "3/4", "4/4", "5/4", "7/4", "5/8", "6/8", "7/8", "12/8"):
        assert validate_meter_request(value) == value
    for bad in ("9/8", "", 3, "6/8 "):
        with pytest.raises(ValueError):
            validate_meter_request(bad)
    assert stored_meter_request({"score_meter_request": "9/8"}) is None  # unreadable is automatic


def test_a_chosen_time_signature_replaces_the_detected_one():
    beats = [index * 0.5 for index in range(48)]
    analysis = {"timing": {"beatsSeconds": beats, "meter": 4, "meterConfidence": 0.9}}
    raw = {"percussionEvents": [], "pitchedNoteEvents": []}
    assert score_meter(analysis, raw) == (4, "analysis", 0.9)
    assert score_meter(analysis, raw, "3/4") == (3, "musician", None)
    assert score_meter(analysis, raw, "6/8") == (3, "musician", None)
    assert score_meter(analysis, raw, "4/4") == (4, "musician", None)
    assert score_meter(analysis, raw, "2/4") == (2, "musician", None)
    assert score_meter(analysis, raw, "5/4") == (5, "musician", None)
    assert score_meter(analysis, raw, "7/4") == (7, "musician", None)
    assert score_compound(analysis, raw, beats_per_measure=2, meter_source="musician", request="2/4") is None
    # 6/8 without a detected pulse: 120 tracked beats per minute are eighths.
    assert score_compound(analysis, raw, beats_per_measure=3, meter_source="musician", request="6/8") == "eighth"
    slow = {"timing": {"beatsSeconds": [index * 0.6 for index in range(48)]}}
    assert score_compound(slow, raw, beats_per_measure=3, meter_source="musician", request="6/8") == "quarter"
    assert score_compound(analysis, raw, beats_per_measure=3, meter_source="musician", request="3/4") is None


def test_the_chord_grid_version_carries_the_choice():
    from app.score_api import chord_grid_is_current

    assert chord_grid_version(None) == "beat-grid-v90"
    assert chord_grid_version("6/8") == "beat-grid-v90+m68"
    assert chord_grid_version(None, tracked=False) is None
    assert chord_grid_version("3/4", tracked=False) == "constant+m34"
    assert chord_grid_is_current("beat-grid-v90", None) and chord_grid_is_current(None, None)
    assert not chord_grid_is_current("beat-grid-v2", None)
    assert not chord_grid_is_current(None, "6/8") and not chord_grid_is_current("beat-grid-v90", "6/8")
    assert chord_grid_is_current("constant+m68", "6/8") and chord_grid_is_current("beat-grid-v90+m68", "6/8")


def _draft(client, job_id):
    assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    return client.get(f"/api/jobs/{job_id}").json()


def test_choosing_a_time_signature_redrafts_bars_and_chords(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/jobs/{job_id}/score/meter").json()["meter"] == "auto"
        job = _draft(client, job_id)
        assert job["score"]["meterChoice"]["meter"] == "auto"
        before = current_score_fingerprint(db.get_job(settings.database_path, job_id))

        response = client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "6/8"})
        assert response.status_code == 200 and response.json()["meter"] == "6/8"
        record = db.get_job(settings.database_path, job_id)
        assert current_score_fingerprint(record) != before  # the saved score is now out of date
        assert client.get(f"/api/jobs/{job_id}").json()["score"]["stale"] is True

        job = _draft(client, job_id)
        steps = {step["key"]: step["outcome"] for step in job["draft"]["progress"]["steps"]}
        assert steps["harmonize"] == "ran"  # chords are heard again on the 6/8 bars
        record = db.get_job(settings.database_path, job_id)
        document = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
        assert document["timing"]["meterSource"] == "musician"
        assert document["timing"]["beatsPerMeasure"] == 3 and document["timing"]["compound"] is True
        assert document["sources"]["meter"] == "6/8"
        assert any("time signature is the one you chose" in warning for warning in document["warnings"])
        heard = json.loads(
            (settings.exports_dir / job_id / audio_chords_file_name(record["harmonized_at"])).read_text(encoding="utf-8")
        )
        assert heard["gridVersion"] in ("beat-grid-v90+m68", "constant+m68")

        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "auto"}).json()["meter"] == "auto"
        assert db.get_job(settings.database_path, job_id)["score_meter_request"] is None


def test_bad_choices_and_busy_scores_are_refused(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    with TestClient(create_app(settings)) as client:
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "9/8"}).status_code == 422
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "6/8", "extra": 1}).status_code == 422
        assert client.put(f"/api/jobs/{'0' * 32}/score/meter", json={"meter": "6/8"}).status_code == 404
        db.update_job(settings.database_path, job_id, score_status="processing")
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "6/8"}).status_code == 409


def test_saved_scores_accept_the_musicians_meter_only_from_schema_14(tmp_path: Path):
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    assert document["schemaVersion"] == 28
    chosen = copy.deepcopy(document)
    chosen["timing"]["meterSource"] = "musician"
    validate_score_artifact(chosen)
    older = copy.deepcopy(chosen)
    older["schemaVersion"] = 13
    older["percussion"].pop("gridUnit")  # from schema 19
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)
    for bad in ("auto", "9/8", None):
        tampered = copy.deepcopy(document)
        tampered["sources"]["meter"] = bad
        with pytest.raises(ScoreArtifactValidationError):
            validate_score_artifact(tampered)


@pytest.mark.parametrize(("meter", "beats", "signature"), [("2/4", 2, "2/4"), ("5/4", 5, "5/4"), ("7/4", 7, "7/4")])
def test_two_five_and_seven_beats_reach_the_score_and_its_exports(tmp_path: Path, meter: str, beats: int, signature: str):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert meter in client.get(f"/api/jobs/{job_id}/score/meter").json()["options"]
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": meter}).status_code == 200
        job = _draft(client, job_id)
        assert job["score"]["status"] == "completed" and job["score"]["stale"] is False
        record = db.get_job(settings.database_path, job_id)
        assert record["score_time_signature"] == signature
        document = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
        assert document["timing"]["beatsPerMeasure"] == beats and document["timing"]["compound"] is False
        assert document["sources"]["meter"] == meter
        starts = [note["quantizedBeat"] - index * beats for index, bar in enumerate(document["measures"]) for note in bar["notes"]]
        assert starts and all(0 <= start < beats for start in starts)
        text = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text
        assert f"<beats>{beats}</beats>" in text and "<beat-type>4</beat-type>" in text
        midi = client.get(f"/api/jobs/{job_id}/score/saved/download?format=midi").content
        assert bytes((0xFF, 0x58, 4, beats, 2)) in midi


def test_two_beats_still_drop_the_eighths_a_tracker_followed():
    from app.score_api import score_beat_grid
    from test_note_metre import recording, song

    analysis, raw = recording(song(4, eighths=2, bars=16), 128, 152.0)
    grid = score_beat_grid(analysis, raw, beats_per_measure=2)
    assert grid.meter == 2 and grid.tempo_bpm == pytest.approx(76.0, abs=0.5)


def test_a_song_in_seven_eighths_is_told_how_to_get_one_bar_each():
    from app.score_api import score_evidence_warnings

    evidence = {
        "meterSource": "musician", "beatsPerMeasure": 7, "tempoBpm": 120.02, "tempoConfidence": 0.9,
        "meterConfidence": None, "tempoStable": True, "percussionEventCount": 80,
    }

    def told(**other) -> bool:
        return any("If you count 7/8" in text for text in score_evidence_warnings({"warnings": []}, {**evidence, **other}))

    assert any("choose 7/8 under Time signature" in text for text in score_evidence_warnings({"warnings": []}, evidence))
    # The eighths are followed already, or there are no sevens.
    assert not told(tempoBpm=240.0) and not told(beatsPerMeasure=5)


def test_four_beats_without_drums_mention_two():
    from app.score_api import score_evidence_warnings

    evidence = {
        "meterSource": "notes", "beatsPerMeasure": 4, "tempoBpm": 90.0, "tempoConfidence": 0.9,
        "meterConfidence": 0.9, "tempoStable": True, "percussionEventCount": 0,
    }
    document = {"warnings": []}
    assert any("choose 2/4" in text for text in score_evidence_warnings(document, evidence))
    assert not any("choose 2/4" in text for text in score_evidence_warnings(document, {**evidence, "beatsPerMeasure": 3}))
