"""A folder of compiled code for this process alone.

librosa compiles its inner loops with numba and keeps the result on disk, next to its own files or in the home
folder. When two processes do that for the first time at the same moment, the files of one end up under the index of
the other. The cache is then damaged for good: every process that reads it is killed by the system, which for PopEx
means that every draft ends the server.

So the server claims a folder in its data folder before librosa is loaded, and holds a lock on it for as long as it
runs. A process that finds it taken compiles into a folder that goes when it does.
"""

from __future__ import annotations

import atexit
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import IO

from app.one_server import try_lock

VARIABLE = "NUMBA_CACHE_DIR"
_held: list[IO[bytes]] = []  # open for as long as the process runs, since closing a file gives its lock back


def claim(data_dir: Path) -> Path | None:
    """Choose the cache folder of this process and tell numba. ``None`` when that is not for PopEx to decide.

    That is when somebody has chosen a folder already, or when numba has been loaded and will not look again.
    """
    if os.environ.get(VARIABLE) or "numba" in sys.modules:
        return None
    folder = Path(data_dir) / "runtime-cache" / "numba"
    if not _take(folder):
        folder = Path(tempfile.mkdtemp(prefix="popex-numba-"))
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
    os.environ[VARIABLE] = str(folder)
    return folder


def _take(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        lock = open(folder / "in-use.lock", "ab")  # noqa: SIM115 - held until the process ends
    except OSError:
        return False  # the data folder cannot be written to
    if try_lock(lock):
        _held.append(lock)
        return True
    lock.close()
    return False


__all__ = ["VARIABLE", "claim"]
