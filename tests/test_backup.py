"""Everything in one file, which brings the library back somewhere else (Cycle 294)."""

from __future__ import annotations

import io
import json
import re
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from app import backup, db
from app.backup import NOTE_NAME, backup_parts, backup_size
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_score_corrections import add, build, client_for, notes_of, saved
from test_score_percussion import create_drum_job

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(tmp_path):
    settings = make_settings(tmp_path / "home")
    client = client_for(settings)
    job_id = create_drum_job(settings)
    build(client, job_id)
    return settings, client, job_id


def download(client) -> zipfile.ZipFile:
    response = client.get("/api/backup/download")
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip"
    assert re.search(r'filename="popex-backup-\d{4}-\d\d-\d\d\.zip"', response.headers["content-disposition"])
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert archive.testzip() is None
    return archive


def test_an_unpacked_backup_is_the_library_somewhere_else(home, tmp_path):
    settings, client, job_id = home
    note = notes_of(saved(client, job_id))[0]["id"]
    assert client.post("/api/compositions", json={"title": "Midnight Train"}).status_code == 201
    with closing(sqlite3.connect(settings.database_path)) as reader:
        # Somebody still reads, so the newest correction stays in the log beside the database.
        reader.execute("BEGIN")
        reader.execute("SELECT count(*) FROM jobs").fetchone()
        assert add(client, job_id, 0, {"op": "delete_note", "target": {"noteId": note}}).status_code == 200
        archive = download(client)
    there = replace(settings, data_dir=tmp_path / "there")
    archive.extractall(there.data_dir)
    assert not list(there.data_dir.glob("*-wal"))
    moved = client_for(there)
    assert saved(moved, job_id)["measures"] == saved(client, job_id)["measures"]
    assert note not in [item["id"] for item in notes_of(saved(moved, job_id))]
    assert [song["title"] for song in moved.get("/api/library").json()["compositions"]] == ["Midnight Train"]
    undone = moved.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 1})
    assert undone.status_code == 200 and note in [item["id"] for item in notes_of(saved(moved, job_id))]


def test_a_backup_holds_the_recordings_and_nothing_else(home, tmp_path):
    settings, client, job_id = home
    elsewhere = tmp_path / "private.txt"
    elsewhere.write_text("not PopEx")
    (settings.data_dir / "stem-models").mkdir()
    (settings.data_dir / "stem-models" / "weights.th").write_bytes(b"0" * 1000)
    left_over = settings.exports_dir / ("f" * 32)
    left_over.mkdir()
    (left_over / "analysis.wav").write_bytes(b"0")
    try:
        (settings.exports_dir / job_id / "link.json").symlink_to(elsewhere)
    except OSError:
        pass  # Windows allows it only to some
    names = download(client).namelist()
    assert names[:2] == [NOTE_NAME, "popex.sqlite3"]
    assert names[2:] and all(name.startswith(f"exports/{job_id}/") for name in names[2:])
    assert not any("link.json" in name for name in names)
    kinds = [name.endswith(".json") for name in names[2:]]
    assert kinds == sorted(kinds, reverse=True)  # what a new draft would replace is read first


def test_the_note_inside_says_how(home):
    _, client, _ = home
    note = download(client).read(NOTE_NAME).decode()
    assert "It holds 1 recording," in note and "empty folder" in note
    heading = re.search(r'see "([^"]+)" in the README', note)[1]
    assert f"### {heading}\n" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_long_files_are_sent_in_pieces(home, monkeypatch):
    settings, _, job_id = home
    sound = bytes(range(256)) * 4096
    (settings.exports_dir / job_id / "long.wav").write_bytes(sound * 3)
    monkeypatch.setattr(backup, "_CHUNK", 64 * 1024)
    parts = list(backup_parts(settings))
    assert len(parts) > 8
    archive = zipfile.ZipFile(io.BytesIO(b"".join(parts)))
    assert archive.read(f"exports/{job_id}/long.wav") == sound * 3


def test_a_file_that_goes_meanwhile_is_left_out(home, monkeypatch):
    settings, _, job_id = home
    gone = settings.exports_dir / job_id / "gone.wav"
    gone.write_bytes(b"0" * 10)
    parts = backup_parts(settings)
    first = next(parts)
    gone.unlink()
    archive = zipfile.ZipFile(io.BytesIO(first + b"".join(parts)))
    assert archive.testzip() is None and not any("gone" in name for name in archive.namelist())


def test_no_backup_while_a_recording_is_worked_on(home):
    settings, client, job_id = home
    about = client.get("/api/backup").json()
    assert about == {"recordings": 1, "bytes": backup_size(settings, [job_id]), "ready": True}
    db.update_job(settings.database_path, job_id, score_status="processing")
    assert client.get("/api/backup").json()["ready"] is False
    refused = client.get("/api/backup/download")
    assert refused.status_code == 409 and "still being worked on" in refused.json()["detail"]


def test_the_size_counts_what_still_lies_in_the_log(tmp_path):
    settings = make_settings(tmp_path)
    settings.ensure_directories()
    with closing(sqlite3.connect(settings.database_path)) as database:
        database.execute("PRAGMA journal_mode=WAL")
        database.execute("CREATE TABLE t (x)")
        database.execute("INSERT INTO t VALUES (zeroblob(200000))")
        database.commit()
        assert settings.database_path.stat().st_size < 200_000 < backup_size(settings, [])
        before = backup_size(settings, [])
    assert settings.database_path.stat().st_size == before == backup_size(settings, [])  # folded in, and the same size


def _press(about: dict) -> dict:
    return _run_node(f"""
const saved=[];document.body={{append() {{}}}};
document.createElement=()=>({{click() {{saved.push(this.href)}},remove() {{}}}});
t.setFetch(async()=>new Response(JSON.stringify({json.dumps(about)}),{{headers:{{"Content-Type":"application/json"}}}}));
const line=document.querySelector("#backup-about"),message=document.querySelector("#backup-message"),box=document.querySelector("#backup");
await t.loadBackup();const before=line.textContent,quiet=message.textContent;await t.saveBackup();
console.log(JSON.stringify({{saved,quiet,before,after:message.textContent,hidden:box.hidden,disabled:document.querySelector("#backup-button").disabled,replaced:line.hidden}}));
""")


def test_the_page_asks_before_it_saves():
    ready = _press({"recordings": 12, "bytes": 3 * 1024**3, "ready": True})
    assert ready["saved"] == ["/api/backup/download"] and not ready["hidden"]
    assert not ready["disabled"] and ready["quiet"] == "" and ready["replaced"]  # keeps the focus; the size is not announced
    assert ready["before"].startswith("All 12 recordings with every score and correction in one file, up to 3")
    assert "how to bring it back" in ready["after"]
    busy = _press({"recordings": 1, "bytes": 10, "ready": False})
    assert busy["saved"] == [] and "still being worked on" in busy["after"] and busy["before"].startswith("Your recording with")
    assert _press({"recordings": 0, "bytes": 10, "ready": True})["hidden"] is True


def test_the_page_has_a_place_for_it():
    page = (ROOT / "app" / "templates" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<div id="backup" class="backup" hidden>\s*<button id="backup-button" type="button"', page)
    assert '<span id="backup-message" role="status"' in page
