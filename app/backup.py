"""Everything a musician would miss, in one file: the recordings, their scores, the corrections and the song library.

The database is copied by SQLite itself, so the copy is whole while PopEx runs; a copy of the file alone can lack the
latest corrections, which may still lie in the log beside it. The ZIP is written while it is sent and needs no room on
the disk. Unpacked into an empty data folder, it is that library.
"""

from __future__ import annotations

import os
import sqlite3
import stat
import tempfile
import time
import zipfile
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

from app.config import Settings

NOTE_NAME = "HOW TO BRING THIS BACK.txt"
_NOTE = """This is a backup of PopEx, made on {date}. It holds {count}, with every score, correction and song.

To bring it back, on this computer or another one:

1. Install PopEx, the same version or a newer one, and stop it if it is running.
2. Look at the folder "data" inside the PopEx folder (or the one that POPEX_DATA_DIR names). If there is something in
   it, give it another name: what it holds is not joined with the backup. Then make a new, empty folder "data".
3. Unpack this file into it. "popex.sqlite3" and "exports" must then lie directly in "data".
4. Start PopEx.

With Docker, see "Backup and moving to another computer" in the README of PopEx.
"""
_CHUNK = 1024 * 1024
_FIRST_ZIP_YEAR = 1980


class _Outbox:
    """Where the ZIP is written to: what is in it is taken away and sent. It cannot go back, and ``zipfile`` knows."""

    def __init__(self) -> None:
        self._parts: list[bytes] = []

    def write(self, data) -> int:
        self._parts.append(bytes(data))
        return len(data)

    def flush(self) -> None:
        """Nothing is held back."""

    def take(self) -> bytes:
        data = b"".join(self._parts)
        self._parts.clear()
        return data


def _files(settings: Settings, job_ids: list[str]) -> list[tuple[Path, os.stat_result]]:
    """The files of these recordings. Those that say what was heard and written come first, the sound after them."""
    found = []
    for job_id in job_ids:
        for folder, _, names in os.walk(settings.exports_dir / job_id):  # does not follow links
            for name in names:
                path = Path(folder, name)
                try:
                    about = path.lstat()
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(about.st_mode):
                    found.append((path, about))
    return sorted(found, key=lambda item: (item[0].suffix != ".json", item[0].as_posix()))


def backup_size(settings: Settings, job_ids: list[str]) -> int:
    """About how many bytes a backup holds before it is packed."""
    with closing(sqlite3.connect(settings.database_path, timeout=30)) as database:
        # Asked of SQLite: the file alone lacks what still lies in the log beside it.
        pages, page_size = (database.execute(f"PRAGMA {name}").fetchone()[0] for name in ("page_count", "page_size"))
    return pages * page_size + sum(about.st_size for _, about in _files(settings, job_ids))


def _entry(name: str, seconds: float, size: int) -> zipfile.ZipInfo:
    moment = time.localtime(seconds)[:6]
    entry = zipfile.ZipInfo(name, moment if moment[0] >= _FIRST_ZIP_YEAR else (_FIRST_ZIP_YEAR, 1, 1, 0, 0, 0))
    entry.compress_type = zipfile.ZIP_DEFLATED
    entry.external_attr = 0o644 << 16
    entry.file_size = size
    return entry


def backup_parts(settings: Settings) -> Iterator[bytes]:
    """The ZIP, piece by piece."""
    outbox, now = _Outbox(), time.time()
    with (
        tempfile.TemporaryDirectory(prefix="popex-backup-") as folder,
        # Sound hardly gets smaller, so the quickest way of packing is taken.
        zipfile.ZipFile(outbox, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive,
    ):
        copy = Path(folder, settings.database_path.name)
        with closing(sqlite3.connect(settings.database_path, timeout=30)) as source, closing(sqlite3.connect(copy)) as target:
            source.backup(target)
            target.execute("PRAGMA journal_mode=DELETE")  # one file, without a log beside it
            job_ids = [row[0] for row in target.execute("SELECT id FROM jobs ORDER BY created_at")]
        count = f"{len(job_ids)} recording{'' if len(job_ids) == 1 else 's'}"
        note = _NOTE.format(date=time.strftime("%Y-%m-%d", time.localtime(now)), count=count).encode()
        archive.writestr(_entry(NOTE_NAME, now, len(note)), note, compresslevel=1)
        for path, about in [(copy, copy.stat()), *_files(settings, job_ids)]:
            name = path.name if path is copy else path.relative_to(settings.data_dir).as_posix()
            try:
                source_file = path.open("rb")
            except FileNotFoundError:
                continue  # deleted since the files were counted
            entry = _entry(name, about.st_mtime, about.st_size)
            with source_file, archive.open(entry, "w") as packed:
                while data := source_file.read(_CHUNK):
                    packed.write(data)
                    if part := outbox.take():
                        yield part
            yield outbox.take()
    yield outbox.take()


__all__ = ["NOTE_NAME", "backup_parts", "backup_size"]
