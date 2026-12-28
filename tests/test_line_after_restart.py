"""What only waited when PopEx stopped goes on when it starts again (Cycle 297)."""

from __future__ import annotations

from threading import Event
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import db
from app.draft_chain import DraftStep, DraftTracker, StepResult
from app.main import construct_score, create_app
from test_app import fake_upload_processor
from test_harmony_api import create_job, make_settings


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


def waiting_file(settings, name: str, *, stage: str = "queued", **fields) -> str:
    """A file that was uploaded and saved, and nothing more."""
    settings.ensure_directories()
    db.init_database(settings.database_path)
    job_id = uuid4().hex
    db.create_job(settings.database_path, job_id, source_type="upload", original_filename=name)
    folder = settings.exports_dir / job_id
    folder.mkdir()
    (folder / "source.mp3").write_bytes(b"sound")
    db.update_job(settings.database_path, job_id, **{
        "status": "processing", "stage": stage, "progress": 15, "preparation_status": "processing", "source_file_name": "source.mp3", **fields,
    })
    return job_id


def until(client, job_id: str, settled) -> dict:
    for _ in range(400):
        job = client.get(f"/api/jobs/{job_id}").json()
        if settled(job):
            return job
        time.sleep(0.02)
    raise AssertionError(job)


@pytest.mark.parametrize("stage", ["queued", "normalizing"])
def test_a_saved_file_is_made_ready_after_a_restart(settings, stage):
    made = []

    def processor(job_id, *rest):
        made.append(job_id)
        return fake_upload_processor(job_id, *rest)

    files = [waiting_file(settings, f"{name}.mp3", stage=stage) for name in ("one", "two", "three")]
    with TestClient(create_app(settings, upload_processor=processor)) as client:
        last = until(client, files[-1], lambda job: job["status"] != "processing")
        assert last["title"] == "three" and last["preparation_status"] == "completed"
    assert made == files  # in the order they came, each once


def test_a_file_that_was_never_saved_whole_is_lost_and_says_so(settings):
    job_id = waiting_file(settings, "half.mp3", stage="validating", source_file_name=None)
    with TestClient(create_app(settings)) as client:
        job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "failed" and job["error"] == "PopEx was stopped before this recording was ready."


def test_a_waiting_draft_is_made_after_a_restart(settings):
    waited, left_alone = create_job(settings), create_job(settings)
    db.update_job(settings.database_path, waited, draft_waiting="draft")
    with TestClient(create_app(settings)) as client:
        job = until(client, waited, lambda job: not job["draft"]["running"])
        assert job["draft"]["progress"]["state"] == "completed" and job["score"]["status"] == "completed"
        assert client.get(f"/api/jobs/{left_alone}").json()["draft"]["progress"] is None
    assert db.get_job(settings.database_path, waited)["draft_waiting"] is None


def test_one_answer_never_says_finished_and_still_at_work(settings, monkeypatch):
    # The recording is read while its score is written, and the draft ends before its progress is asked for.
    at_work, go_on = Event(), Event()

    def slow_score(*arguments, **options):
        at_work.set()
        assert go_on.wait(20)
        return construct_score(*arguments, **options)

    job_id = create_job(settings)
    db.update_job(settings.database_path, job_id, draft_waiting="draft")
    app = create_app(settings, score_processor=slow_score)
    read = db.get_job

    def read_just_before_the_end(path, wanted):
        record = read(path, wanted)
        if wanted == job_id and record["score_status"] == "processing" and at_work.is_set() and not go_on.is_set():
            go_on.set()
            deadline = time.monotonic() + 20
            while not app.state.draft_tracker.status(job_id)["finishedAt"] and time.monotonic() < deadline:
                time.sleep(0.01)
        return record

    with TestClient(app) as client:
        assert at_work.wait(20)
        monkeypatch.setattr(db, "get_job", read_just_before_the_end)
        job = client.get(f"/api/jobs/{job_id}").json()
    assert go_on.is_set()
    assert (job["draft"]["progress"]["state"], job["score"]["status"]) == ("completed", "completed")


def test_what_was_at_work_does_not_start_by_itself(settings):
    drafted, analysed = create_job(settings), create_job(settings)
    # The turn of the first had come, so nothing says that it waits. The second was still listened to.
    db.update_job(settings.database_path, drafted, transcription_status="processing")
    db.update_job(settings.database_path, analysed, status="processing", analysis_status="processing", draft_waiting="draft")
    with TestClient(create_app(settings)) as client:
        for job_id in (drafted, analysed):
            job = client.get(f"/api/jobs/{job_id}").json()
            assert job["draft"]["progress"] is None and job["draft"]["canStart"] is True
    assert db.get_job(settings.database_path, analysed)["draft_waiting"] is None


def test_the_api_notes_who_waits_until_the_turn_comes(settings, monkeypatch):
    job_id = create_job(settings)
    run = DraftTracker.run
    monkeypatch.setattr(DraftTracker, "run", lambda *_args, **_options: None)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post(f"/api/jobs/{job_id}/draft", json={"allowModelDownload": True}).status_code == 202
        assert db.get_job(settings.database_path, job_id)["draft_waiting"] == "draft-with-model"
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 409  # and it is not noted a second time
        assert db.get_job(settings.database_path, job_id)["draft_waiting"] == "draft-with-model"
        app.state.draft_tracker.forget(job_id)
        monkeypatch.setattr(DraftTracker, "run", run)
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    assert db.get_job(settings.database_path, job_id)["draft_waiting"] is None


def test_the_turn_is_noted_before_the_first_step():
    told: list[str] = []
    tracker = DraftTracker(on_turn=lambda job_id: told.append(job_id) or 1 / 0)
    steps = [DraftStep("score", "Writing the score", True, lambda *_: StepResult("ran", None if told else "too early"))]
    assert tracker.claim("a", steps)
    tracker.run("a", steps, readiness=lambda _: ("ready", None), timeout_seconds=1)
    assert told == ["a"] and tracker.status("a")["state"] == "completed"  # a note that fails stops no draft
