"""No two PopEx processes write to one folder of compiled code (Cycle 205)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from app import compiled_cache

ROOT = Path(__file__).resolve().parents[1]
HOLD = """
import sys
from pathlib import Path
from app.compiled_cache import claim
print(claim(Path(sys.argv[1])), flush=True)
sys.stdin.readline()
"""


def start(data: Path) -> subprocess.Popen:
    environment = {name: value for name, value in os.environ.items() if name != compiled_cache.VARIABLE}
    return subprocess.Popen(
        [sys.executable, "-c", HOLD, str(data)], cwd=ROOT, env=environment, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )


def test_two_processes_never_share_a_folder(tmp_path: Path) -> None:
    kept = str(tmp_path / "runtime-cache" / "numba")
    first = start(tmp_path)
    assert first.stdout.readline().strip() == kept
    second = start(tmp_path)
    other = Path(second.stdout.readline().strip())
    assert str(other) != kept and other.is_dir()
    second.communicate("\n", timeout=30)
    assert not other.exists()  # it goes with its process
    # A server that is killed gives the folder back, with what was compiled.
    first.kill()
    first.communicate(timeout=30)
    third = start(tmp_path)
    assert third.stdout.readline().strip() == kept
    third.communicate("\n", timeout=30)


def test_a_folder_that_somebody_chose_is_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(compiled_cache.VARIABLE, "/somewhere")
    assert compiled_cache.claim(tmp_path) is None
    assert os.environ[compiled_cache.VARIABLE] == "/somewhere" and not list(tmp_path.iterdir())


def test_nothing_is_changed_once_numba_is_loaded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(compiled_cache.VARIABLE, raising=False)
    monkeypatch.setitem(sys.modules, "numba", object())
    assert compiled_cache.claim(tmp_path) is None
    assert compiled_cache.VARIABLE not in os.environ


def test_without_a_place_to_keep_it_a_folder_for_now_is_used(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(compiled_cache.VARIABLE, "")
    monkeypatch.delitem(sys.modules, "numba", raising=False)
    monkeypatch.setattr(compiled_cache.tempfile, "tempdir", str(tmp_path))
    (tmp_path / "a-file").write_text("in the way")
    folder = compiled_cache.claim(tmp_path / "a-file")
    assert folder is not None and folder.parent == tmp_path and folder.is_dir()
    assert os.environ[compiled_cache.VARIABLE] == str(folder)


def test_the_server_claims_its_folder_before_librosa_is_loaded(tmp_path: Path) -> None:
    script = """
import json, sys
import app.main
import numba
print(json.dumps([numba.config.CACHE_DIR, "librosa" in sys.modules]))
"""
    environment = {name: value for name, value in os.environ.items() if name != compiled_cache.VARIABLE}
    done = subprocess.run(
        [sys.executable, "-c", script], cwd=ROOT, env={**environment, "POPEX_DATA_DIR": str(tmp_path)}, text=True, capture_output=True, timeout=120, check=True
    )
    assert json.loads(done.stdout.strip().splitlines()[-1]) == [str(tmp_path / "runtime-cache" / "numba"), True]
