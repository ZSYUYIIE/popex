"""A file that is here already is not added a second time by accident (Cycle 300)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from test_app import failing_upload_processor, fake_upload_processor
from test_harmony_api import make_settings


def add(client, name: str, sound: bytes, **fields):
    return client.post("/api/uploads", files={"file": (name, sound, "audio/mpeg")}, data=fields)


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


def test_the_same_file_under_another_name_is_refused_and_leaves_nothing(settings):
    with TestClient(create_app(settings, upload_processor=fake_upload_processor)) as client:
        first = add(client, "Midnight Train.mp3", b"sound").json()
        refused = add(client, "copy of it.mp3", b"sound")
        assert refused.status_code == 409
        assert refused.json() == {"detail": "This file is already here as “Midnight Train”.", "jobId": first["id"]}
        assert [job["id"] for job in client.get("/api/jobs").json()] == [first["id"]]
        assert [folder.name for folder in settings.exports_dir.iterdir()] == [first["id"]]
        # The same length is not the same sound, and who asks for a second one gets it.
        assert add(client, "Midnight Train.mp3", b"SOUND").status_code == 202
        assert add(client, "Midnight Train.mp3", b"sound", again="true").status_code == 202
        assert len(client.get("/api/jobs").json()) == 3


def test_a_recording_that_failed_or_lost_its_file_is_no_copy(settings):
    with TestClient(create_app(settings, upload_processor=failing_upload_processor)) as client:
        assert add(client, "broken.mp3", b"sound").status_code == 202
        assert add(client, "broken.mp3", b"sound").status_code == 202
    with TestClient(create_app(settings, upload_processor=fake_upload_processor)) as client:
        job_id = add(client, "song.mp3", b"sound").json()["id"]
        source = db.get_job(settings.database_path, job_id)["source_file_name"]
        (settings.exports_dir / job_id / source).unlink()
        assert add(client, "song.mp3", b"sound").status_code == 202
