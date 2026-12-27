"""Processes for the training scripts, which do not damage librosa's compiled code.

numba compiles a function and then a wrapper that calls it, and saves both. The wrapper finds the function by a name
that only fits the function saved with it. When several processes compile the same function for the first time at once,
one of them can load the wrapper of another next to a function of its own. The name then leads nowhere and the system
kills the process, and what is left in the folder can kill every later one too.

So the processes of these pools use compiled code that is there, and save none. When nothing has been saved yet, each
of them compiles for itself, which takes half a minute.

The server does not need this: it has a folder of compiled code to itself (``app/compiled_cache.py``).
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import multiprocessing


def pool(workers: int | None = None, *, spawn: bool = False) -> ProcessPoolExecutor:
    """A pool of processes that save no compiled code."""
    context = multiprocessing.get_context("spawn") if spawn else None
    return ProcessPoolExecutor(workers, mp_context=context, initializer=save_no_compiled_code)


def save_no_compiled_code() -> None:
    from numba.core.caching import IndexDataCacheFile

    IndexDataCacheFile.save = lambda *_arguments: None
