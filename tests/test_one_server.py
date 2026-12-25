"""A second PopEx on the same data stops before it changes anything (Cycle 205)."""

from __future__ import annotations

import errno
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest

from app import db, one_server
from app.main import create_app
from app.one_server import DataFolderInUse, only_server
from test_harmony_api import create_job, make_settings

ROOT = Path(__file__).resolve().parents[1]
HOLD = """
import sys
from pathlib import Path
from app.one_server import only_server
with only_server(Path(sys.argv[1])):
    print("held", flush=True)
    sys.stdin.readline()
"""


@pytest.fixture
def another(tmp_path: Path):
    """Another process that holds the data folder."""
    process = subprocess.Popen(
        [sys.executable, "-c", HOLD, str(tmp_path)], cwd=ROOT, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    assert process.stdout.readline().strip() == "held"
    yield process
    if process.poll() is None:
        process.communicate("\n", timeout=30)


def test_a_second_server_says_so_and_leaves_running_jobs_alone(tmp_path: Path, another: subprocess.Popen) -> None:
    settings = make_settings(tmp_path)
    assert settings.data_dir == tmp_path
    job_id = create_job(settings)
    db.update_job(settings.database_path, job_id, status="processing", analysis_status="processing")
    with pytest.raises(DataFolderInUse, match="already running with this data folder"):
        with TestClient(create_app(settings)):
            pass
    assert db.get_job(settings.database_path, job_id)["analysis_status"] == "processing"

    another.kill()  # however it ends, the folder is free then, and what it left is cleaned up
    another.communicate(timeout=30)
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/health").status_code == 200
    assert db.get_job(settings.database_path, job_id)["analysis_status"] == "failed"


def test_apps_of_one_process_share_the_folder(tmp_path: Path) -> None:
    lock = tmp_path.resolve() / one_server.LOCK_NAME
    with only_server(tmp_path):
        with only_server(tmp_path):
            assert one_server._held[lock][1] == 2
        assert one_server._held[lock][1] == 1
    assert lock not in one_server._held
    with only_server(tmp_path):  # and it can be taken again
        pass


@pytest.mark.parametrize(("number", "free"), [(errno.EACCES, False), (errno.EAGAIN, False), (errno.ENOLCK, True), (errno.EOPNOTSUPP, True)])
def test_a_drive_without_locks_counts_as_free(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, number: int, free: bool) -> None:
    def refuse(*_arguments: object) -> None:
        raise OSError(number, "no")

    if sys.platform == "win32":
        import msvcrt

        monkeypatch.setattr(msvcrt, "locking", refuse)
    else:
        import fcntl

        monkeypatch.setattr(fcntl, "flock", refuse)
    with open(tmp_path / "file", "ab") as file:
        assert one_server.try_lock(file) is free
