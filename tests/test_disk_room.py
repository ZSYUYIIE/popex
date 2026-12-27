"""A disk that is nearly full is told of before the work starts, and a recording can always be deleted (Cycle 274)."""

from __future__ import annotations

import sqlite3
from collections import namedtuple
from dataclasses import replace

import pytest

from app import db, disk_room, media
from app.disk_room import copy_and_draft_mb, draft_mb, is_full, shortage
from test_harmony_api import make_settings
from test_score_corrections import client_for
from test_score_percussion import create_drum_job

Disk = namedtuple("Disk", "total used free")


@pytest.fixture
def free_mb(monkeypatch):
    def leave(megabytes, total=500_000):
        monkeypatch.setattr(disk_room.shutil, "disk_usage", lambda _folder: Disk(total * 10**6, 0, int(megabytes * 10**6)))

    return leave


def test_how_much_room_is_asked_for(tmp_path, free_mb):
    # 29 minutes: 307 MB for the copy, 125 for the draft that was measured, and some to spare.
    assert 460 < copy_and_draft_mb(29 * 60) < 500 and 125 < draft_mb(29 * 60) < 200
    assert draft_mb(60, stems=True) - draft_mb(60) == pytest.approx(4 * 10.584)
    assert copy_and_draft_mb(None) == draft_mb(None) == 0
    free_mb(149)
    assert shortage(tmp_path, 99) is None
    assert shortage(tmp_path, 100).startswith("The disk is nearly full: PopEx needs about 150 MB for this, and 149 MB are free.")
    assert "2.1 GB" in shortage(tmp_path, 2050)


def test_a_folder_that_does_not_say_is_not_called_full(tmp_path, monkeypatch, free_mb):
    free_mb(0, total=0)
    assert shortage(tmp_path, 10) is None and not is_full(tmp_path)
    free_mb(1)
    assert is_full(tmp_path)

    def unknown(_folder):
        raise OSError("not now")

    monkeypatch.setattr(disk_room.shutil, "disk_usage", unknown)
    assert shortage(tmp_path, 10) is None and not is_full(tmp_path)


def test_an_upload_without_room_is_refused_and_leaves_nothing(tmp_path, free_mb):
    settings = make_settings(tmp_path)
    with client_for(settings) as client:
        free_mb(40)
        answer = client.post("/api/uploads", files={"file": ("song.wav", b"RIFF" * 9, "audio/wav")})
        assert answer.status_code == 507 and "nearly full" in answer.json()["detail"]
        assert client.get("/api/jobs").json() == []


def test_a_draft_without_room_does_not_start(tmp_path, free_mb):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    db.update_job(settings.database_path, job_id, duration_seconds=600.0)
    with client_for(settings) as client:
        free_mb(100)
        answer = client.post(f"/api/jobs/{job_id}/draft")
        assert answer.status_code == 507 and "about 110 MB" in answer.json()["detail"]
        assert client.get(f"/api/jobs/{job_id}").json()["draft"]["running"] is False


def _prepare(settings, monkeypatch, normalize):
    folder = settings.exports_dir / ("a" * 32)
    folder.mkdir(parents=True)
    (folder / "source.wav").write_bytes(b"sound")
    monkeypatch.setattr(media, "probe_media", lambda *_: {
        "duration_seconds": 600.0, "format_name": "wav", "sample_rate": 44100, "channel_count": 2,
    })
    monkeypatch.setattr(media, "normalize_audio", normalize)
    with pytest.raises(media.MediaProcessingError) as error:
        media.process_upload("a" * 32, "source.wav", "song.wav", settings, lambda *_: None, lambda *_: None)
    return folder, str(error.value)


def test_a_recording_too_long_for_the_disk_is_told_before_it_is_copied(tmp_path, monkeypatch, free_mb):
    free_mb(200)
    settings = replace(make_settings(tmp_path), max_duration_seconds=1800)
    folder, said = _prepare(settings, monkeypatch, lambda *_: pytest.fail("it was copied"))
    assert "about 216 MB" in said and not folder.exists()


def test_an_uploaded_recording_that_is_too_long_says_so(tmp_path, monkeypatch):
    settings = replace(make_settings(tmp_path), max_duration_seconds=300)
    _folder, said = _prepare(settings, monkeypatch, lambda *_: pytest.fail("it was copied"))
    assert said.startswith("This recording lasts 10 minutes, and PopEx takes up to 5 minutes.")


def test_half_a_copy_is_not_left_behind(tmp_path, monkeypatch):
    def breaks_off(_source, output, _settings):
        output.write_bytes(b"half")
        raise media.MediaProcessingError("No space left on device")

    folder, _said = _prepare(replace(make_settings(tmp_path), max_duration_seconds=1800), monkeypatch, breaks_off)
    assert [path.name for path in folder.iterdir()] == ["source.wav"]


def test_a_link_without_room_is_not_fetched(tmp_path, free_mb):
    free_mb(20)
    settings = make_settings(tmp_path)
    with pytest.raises(media.MediaProcessingError, match="nearly full"):
        media.process_url("b" * 32, "https://youtu.be/x", settings, lambda *_: None, lambda *_: None)


def _full_database(settings, monkeypatch, frees=True):
    """The database notes nothing until the files of a recording have made room."""
    delete = db.delete_job

    def try_to(path, job_id):
        if not frees or any(settings.exports_dir.iterdir()):
            raise sqlite3.OperationalError("database or disk is full")
        return delete(path, job_id)

    monkeypatch.setattr(db, "delete_job", try_to)


def test_a_recording_can_be_deleted_from_a_full_disk(tmp_path, monkeypatch, free_mb):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        _full_database(settings, monkeypatch)
        free_mb(0)
        assert client.delete(f"/api/jobs/{job_id}").status_code == 200
        assert client.get("/api/jobs").json() == [] and not list(settings.exports_dir.iterdir())


def test_when_nothing_can_be_freed_the_disk_is_named(tmp_path, monkeypatch, free_mb):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        _full_database(settings, monkeypatch, frees=False)
        free_mb(0)
        answer = client.delete(f"/api/jobs/{job_id}")
        assert answer.status_code == 507 and "The disk is full" in answer.json()["detail"]


def test_another_trouble_of_the_database_keeps_the_files(tmp_path, monkeypatch):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    before = sorted(path.name for path in (settings.exports_dir / job_id).iterdir())
    with client_for(settings):
        _full_database(settings, monkeypatch, frees=False)
        from app.recording_removal import remove_recording

        with pytest.raises(sqlite3.OperationalError):
            remove_recording(settings, job_id)
    assert sorted(path.name for path in (settings.exports_dir / job_id).iterdir()) == before
