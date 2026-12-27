# Runs on Windows and the Mac finish

## Why

The whole test suite runs on Windows and the Mac after each merge, and takes longer there than the time between two merges. Each merge cancelled the run before it, so from Cycle 295 to 302 no run on Windows was completed.

## What changes

On main, a run that has started is finished. A run that still waits gives way to the newest commit. For a pull request a new push still cancels the run before it.
