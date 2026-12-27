# Start without the internet

## Why

PopEx is local-first, but on Windows it could not be started without the internet. `run_windows.ps1` updated pip and installed PopEx again at every start, and stopped when that failed. Tried with a package index that does not answer and every package already there, the installation ends with "No matching distribution found for setuptools>=77".

It also started PopEx with `--reload`. That option is for developers: whenever a file of the program changes, as an update does, PopEx starts again, also in the middle of a draft.

## What changes

- The launcher installs the first time, and again when `pyproject.toml` has changed. Otherwise it just starts PopEx.
- When the Python that `.venv` was made with is gone, it says so, and what to do.
- No `--reload` in the launcher or in the README's way to use PopEx. The README names it for work on PopEx itself.
- The Windows job of the CI starts the launcher without a package index.
