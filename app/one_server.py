"""One PopEx per data folder.

A server that starts takes the jobs it finds unfinished for the remains of a crash and marks them as interrupted. That
is wrong when another PopEx is working on them, and a second one is easily started by accident: uvicorn runs the start
of the app before it finds that the port is taken. Two servers that start together on new data also trip over each
other when they create the database.

So the server holds a lock on its data folder for as long as it runs, and one that finds the folder in use stops
before it has changed anything. The system gives the lock back when a server ends in whatever way.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import errno
import os
from pathlib import Path
from typing import IO

LOCK_NAME = ".popex-in-use.lock"
MESSAGE = (
    "PopEx is already running with this data folder. Use the page that is open in your browser, or stop the other "
    "PopEx first. To run two at once, give the second one a data folder of its own with POPEX_DATA_DIR."
)
#: Locks held by this process with how many apps use each. Closing a file gives its lock back.
_held: dict[Path, tuple[IO[bytes], int]] = {}


class DataFolderInUse(RuntimeError):
    """Another PopEx works with this data folder."""


@contextmanager
def only_server(data_dir: Path) -> Iterator[None]:
    """Hold the data folder. Several apps of one process, as in tests, share it."""
    path = Path(data_dir).resolve() / LOCK_NAME
    lock, users = _held.get(path, (None, 0))
    if lock is None:
        lock = open(path, "ab")  # noqa: SIM115 - closed below, when the last app of this process is done
        if not try_lock(lock):
            lock.close()
            raise DataFolderInUse(MESSAGE)
    _held[path] = lock, users + 1
    try:
        yield
    finally:
        lock, users = _held.pop(path)
        if users > 1:
            _held[path] = lock, users - 1
        else:
            lock.close()


def try_lock(file: IO[bytes]) -> bool:
    """Lock an open file for this process, or say that another one has it.

    Some network drives know no locks. There the file counts as free, as everything did before.
    """
    try:
        if os.name == "nt":
            import msvcrt

            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        return error.errno not in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK, getattr(errno, "EDEADLOCK", None))
    return True


__all__ = ["DataFolderInUse", "LOCK_NAME", "MESSAGE", "only_server", "try_lock"]
