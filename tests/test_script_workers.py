"""Training scripts do not damage librosa's compiled code when they start together (Cycle 292)."""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

pytest.importorskip("numba")

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

# Functions of the kind that librosa finds beats and peaks with, compiled for the first time by four processes at once.
COMPILED = """
@numba.guvectorize(["void(float32[:], float32[:])", "void(float64[:], float64[:])"], "(n)->(n)", cache=True, nopython=True)
def add_{number}(values, out):
    for index in range(len(values)):
        out[index] = values[index] + {number}
"""
FUNCTIONS = 6
PROGRAM = """
import sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from concurrent.futures import ProcessPoolExecutor
import workers
def work(number):
    import compiled, numpy
    adds = [getattr(compiled, f"add_{k}") for k in range(6)]
    return [float(add(numpy.zeros(3, numpy.float32 if number % 2 else numpy.float64))[0]) for add in adds]
if __name__ == "__main__":
    with (workers.pool(4) if sys.argv[3] == "pool" else ProcessPoolExecutor(4)) as pool:
        for answer in pool.map(work, range(4)):
            assert answer == list(range(len(answer))), answer
"""


def first_start(folder: Path, how: str) -> int:
    """The exit code of a program whose processes compile everything at once, with nothing saved before."""
    module = "import numba\n" + "".join(COMPILED.format(number=number) for number in range(FUNCTIONS))
    (folder / "compiled.py").write_text(module, encoding="utf-8")
    program = folder / "program.py"
    program.write_text(PROGRAM, encoding="utf-8")
    environment = {**os.environ, "NUMBA_CACHE_DIR": str(folder / "saved")}
    return subprocess.run(
        [sys.executable, str(program), str(SCRIPTS), str(folder), how],
        env=environment, capture_output=True, timeout=300,
    ).returncode


def test_processes_that_compile_the_same_at_once_all_live(tmp_path: Path) -> None:
    assert first_start(tmp_path, "pool") == 0
    assert not list((tmp_path / "saved").rglob("*.nb*"))  # and leave nothing that harms later ones


def test_every_script_with_a_pool_uses_these_processes() -> None:
    for script in SCRIPTS.glob("*.py"):
        if script.name != "workers.py":
            assert not re.search(r"ProcessPoolExecutor|multiprocessing\.Pool", script.read_text(encoding="utf-8")), script.name
