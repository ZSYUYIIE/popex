"""A recording can be deleted, with everything that belongs to it and nothing else (Cycle 155)."""

from __future__ import annotations

import json
import os
import sqlite3

import pytest

from app import db, recording_removal
from app.recording_removal import finish_removals, remove_recording
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_corrections import build, client_for, saved
from test_score_percussion import create_drum_job


def _with_correction(client, job_id: str) -> None:
    build(client, job_id)
    note = next(note for measure in saved(client, job_id)["measures"] for note in measure["notes"])
    answer = client.post(f"/api/jobs/{job_id}/score/corrections", json={"expectedRevision": 0, "operation": {"op": "delete_note", "target": {"noteId": note["id"]}}})
    assert answer.status_code == 200, answer.text


def test_everything_of_one_recording_goes_and_nothing_of_another(tmp_path) -> None:
    settings = make_settings(tmp_path)
    gone, stays = create_drum_job(settings), create_drum_job(settings)
    with client_for(settings) as client:
        for job_id in (gone, stays):
            _with_correction(client, job_id)
        answer = client.delete(f"/api/jobs/{gone}")
        assert answer.status_code == 200 and answer.json() == {"deleted": True, "id": gone}
        assert client.get(f"/api/jobs/{gone}").status_code == 404
        assert client.get(f"/api/jobs/{gone}/score/saved").status_code == 404
        assert client.delete(f"/api/jobs/{gone}").status_code == 404
        assert [job["id"] for job in client.get("/api/jobs").json()] == [stays]
        assert saved(client, stays)["corrections"]["activeCount"] == 1
    assert [path.name for path in settings.exports_dir.iterdir()] == [stays]
    with sqlite3.connect(settings.database_path) as connection:
        assert connection.execute("SELECT job_id FROM score_corrections").fetchall() == [(stays,)]


def test_its_name_is_not_left_in_the_database_file(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        db.update_job(settings.database_path, job_id, title="Unreleased Demo Seven")
        assert client.delete(f"/api/jobs/{job_id}").status_code == 200
        left = b"".join(path.read_bytes() for path in settings.data_dir.glob("popex.sqlite3*"))
        assert b"Unreleased Demo Seven" not in left and job_id.encode() not in left


def test_a_song_of_the_library_stays_when_its_recording_goes(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        song = client.post("/api/compositions", json={"title": "Midnight Train"}).json()
        filed = client.put(f"/api/jobs/{job_id}/version", json={"arrangementId": song["arrangementId"], "label": None, "kind": None})
        assert filed.status_code == 200, filed.text
        assert client.delete(f"/api/jobs/{job_id}").status_code == 200
        songs = client.get("/api/library").json()["compositions"]
        assert [item["title"] for item in songs] == ["Midnight Train"]
        # Now that nothing is filed under it, the song can go too.
        assert client.delete(f"/api/compositions/{song['id']}").status_code == 200


@pytest.mark.parametrize("field", ["status", "separation_status", "score_status"])
def test_a_recording_that_is_worked_on_stays_whole(tmp_path, field) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        with sqlite3.connect(settings.database_path) as connection:
            connection.execute(f"UPDATE jobs SET {field} = 'processing' WHERE id = ?", (job_id,))
        answer = client.delete(f"/api/jobs/{job_id}")
        assert answer.status_code == 409 and "still working" in answer.json()["detail"]
        assert (settings.exports_dir / job_id).is_dir() and client.get(f"/api/jobs/{job_id}").status_code == 200


def test_a_file_in_use_leaves_everything(tmp_path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)

    def refuse(*_args):
        raise PermissionError(13, "in use", str(tmp_path))

    with client_for(settings) as client:
        monkeypatch.setattr(recording_removal.os, "replace", refuse)
        answer = client.delete(f"/api/jobs/{job_id}")
        monkeypatch.undo()
        assert answer.status_code == 409 and "Nothing was deleted" in answer.json()["detail"]
        assert str(tmp_path) not in answer.text  # no local path leaves the app
        assert client.get(f"/api/jobs/{job_id}").status_code == 200 and (settings.exports_dir / job_id).is_dir()


def test_a_step_that_starts_in_between_wins(tmp_path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    settings.ensure_directories()
    db.init_database(settings.database_path)
    job_id = create_drum_job(settings)
    files = sorted(path.name for path in (settings.exports_dir / job_id).rglob("*"))
    monkeypatch.setattr(recording_removal.db, "delete_job", lambda *_args: "busy")
    assert remove_recording(settings, job_id) == "busy"
    assert sorted(path.name for path in (settings.exports_dir / job_id).rglob("*")) == files

    def broken(*_args):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(recording_removal.db, "delete_job", broken)
    with pytest.raises(sqlite3.OperationalError):
        remove_recording(settings, job_id)
    assert sorted(path.name for path in (settings.exports_dir / job_id).rglob("*")) == files


def test_a_removal_cut_short_is_finished_or_put_back(tmp_path) -> None:
    settings = make_settings(tmp_path)
    settings.ensure_directories()
    db.init_database(settings.database_path)
    alive, outside = create_drum_job(settings), tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "mine.txt").write_text("mine")
    os.replace(settings.exports_dir / alive, settings.exports_dir / f".removing-{alive}")
    dead = settings.exports_dir / f".removing-{'d' * 32}"
    dead.mkdir()
    (dead / "analysis.wav").write_bytes(b"x")
    os.symlink(outside, settings.exports_dir / f".removing-{'e' * 32}")
    (settings.exports_dir / ".removing-notes").mkdir()
    finish_removals(settings)
    assert (settings.exports_dir / alive).is_dir() and not dead.exists()
    # Only folders this program set aside itself are touched.
    assert (outside / "mine.txt").read_text() == "mine" and (settings.exports_dir / ".removing-notes").is_dir()


@pytest.mark.parametrize("job_id", ["..", "A" * 32, "0" * 31, "%2e%2e"])
def test_only_a_recording_can_be_named(tmp_path, job_id) -> None:
    settings = make_settings(tmp_path)
    with client_for(settings) as client:
        assert client.delete(f"/api/jobs/{job_id}").status_code in {404, 405}
        assert settings.exports_dir.is_dir()


def test_the_page_asks_first_and_says_what_goes() -> None:
    job = {"id": "a" * 32, "title": "Loud <b>", "source_type": "upload", "status": "completed", "score": SUMMARY}
    result = _run_node(f"""
const job={json.dumps(job)};const calm=t.renderJob(job),busy=t.renderJob({{...job,score:{{...job.score,status:"processing"}}}}),drafting=t.renderJob({{...job,draft:{{running:true}}}}),link=t.renderJob({{...job,source_type:"youtube"}});
t.setDetail(job.id,{{corrections:{{activeCount:2}}}});console.log(JSON.stringify({{calm,busy,drafting,link,two:t.renderJob(job)}}));
""")
    calm = result["calm"][result["calm"].index('class="recording-removal"') :]
    assert "It cannot be undone." in calm and "Your own file and the scores you downloaded stay" in calm
    assert "Delete “Loud &lt;b&gt;”</button>" in calm and "Keep it</button>" in calm and "<b>" not in calm
    assert calm.index("<summary>") < calm.index('data-action="delete-recording"')
    assert "recording-removal" not in result["busy"] and "recording-removal" not in result["drafting"]
    assert "Your own file" not in result["link"][result["link"].index("recording-removal") :]
    assert "its score and your 2 corrections" in result["two"]
