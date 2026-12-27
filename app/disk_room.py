"""Is there room on the disk for what comes next? Asked before a step starts, not found out in the middle.

On a full disk even the note that a step has failed cannot be saved, and a recording then seems to be worked on for
good. So some room is always left for the database.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

#: Left for the database, corrections and other programs.
SPARE_MB = 50
#: 44,100 Hz, two sides, 16 bits: the copy that PopEx listens to and plays, and each separated stem.
WAV_MB_PER_MINUTE = 44_100 * 2 * 2 * 60 / 1_000_000
#: What the steps of a draft save. 29 dense minutes took 125 MB, and a draft made again is kept beside the old one.
DRAFT_MB_PER_MINUTE = 6.0
STEMS = 4


def shortage(folder: Path, needed_mb: float) -> str | None:
    """What to tell the musician when ``needed_mb`` do not fit beside the spare room, else ``None``."""
    try:
        disk = shutil.disk_usage(folder)
    except OSError:
        return None  # then the step itself will tell
    if disk.total <= 0:  # some network folders do not say
        return None
    needed, free = needed_mb + SPARE_MB, disk.free / 1_000_000
    if free >= needed:
        return None
    return (
        f"The disk is nearly full: PopEx needs about {_size(math.ceil(needed))} for this, and {_size(int(free))} are free. "
        "Make room on the disk that holds the PopEx data folder, or delete recordings that you no longer need, and try again."
    )


def is_full(folder: Path) -> bool:
    """Is there no room even for the database to note something?"""
    try:
        disk = shutil.disk_usage(folder)
    except OSError:
        return False
    return disk.total > 0 and disk.free < 2_000_000


def copy_and_draft_mb(seconds: float | None) -> float:
    return (WAV_MB_PER_MINUTE + DRAFT_MB_PER_MINUTE) * (seconds or 0) / 60


def draft_mb(seconds: float | None, *, stems: bool = False) -> float:
    return (DRAFT_MB_PER_MINUTE + STEMS * WAV_MB_PER_MINUTE * stems) * (seconds or 0) / 60


def _size(megabytes: int) -> str:
    return f"{megabytes} MB" if megabytes < 1000 else f"{megabytes / 1000:.1f} GB"


__all__ = ["SPARE_MB", "copy_and_draft_mb", "draft_mb", "is_full", "shortage"]
