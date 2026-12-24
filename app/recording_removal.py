"""Deleting a recording: its files, its score and its corrections, all or nothing.

The files are first set aside under another name, which either works for the whole
folder or changes nothing. Then the database row goes, with the corrections that
belong to it. Only after that are the files deleted. A folder that was set aside
when the program stopped is finished, or put back, the next time it starts.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
from pathlib import Path

from app import db
from app.config import Settings
from app.media import MediaProcessingError, secure_job_dir

_SET_ASIDE = ".removing-"
_LOGGER = logging.getLogger(__name__)


class RemovalError(RuntimeError):
    """The recording is still there, with everything that belongs to it."""


def _delete_folder(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)
    if folder.exists():
        _LOGGER.warning("Some files of a deleted recording are in use; they are deleted at the next start.")


def remove_recording(settings: Settings, job_id: str) -> str:
    """Delete one recording: ``deleted``, ``missing``, or ``busy`` while a step works on it."""
    record = db.get_job(settings.database_path, job_id)
    if record is None:
        return "missing"
    if db.job_is_busy(record):
        return "busy"
    try:
        folder = secure_job_dir(settings, job_id)
    except MediaProcessingError as error:
        raise RemovalError(str(error)) from None
    aside = folder.with_name(_SET_ASIDE + job_id)
    moved = False
    if folder.exists():
        try:
            os.replace(folder, aside)
            moved = True
        except OSError as error:
            raise RemovalError("A file of this recording is in use.") from error
    try:
        outcome = db.delete_job(settings.database_path, job_id)
    except Exception:
        if moved:
            os.replace(aside, folder)
        raise
    if outcome != "deleted":
        if moved:
            os.replace(aside, folder)
        return outcome
    if moved:
        _delete_folder(aside)
    return "deleted"


def finish_removals(settings: Settings) -> None:
    """Deal with folders that were set aside when the program stopped."""
    for aside in settings.exports_dir.glob(_SET_ASIDE + "*"):
        job_id = aside.name.removeprefix(_SET_ASIDE)
        if re.fullmatch(r"[a-f0-9]{32}", job_id) is None or aside.is_symlink() or not aside.is_dir():
            continue
        folder = aside.with_name(job_id)
        if db.get_job(settings.database_path, job_id) is None:
            _delete_folder(aside)
        elif not folder.exists():
            os.replace(aside, folder)


__all__ = ["RemovalError", "finish_removals", "remove_recording"]
