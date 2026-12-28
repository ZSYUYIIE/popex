# Tests on every core

## Why

CI runs about 4500 tests one after another on runners with four cores. The slowest of its three test jobs took 9.7 to 10.3 minutes in the last three pull requests, and every change waits for it.

## What changes

- The test jobs run `pytest -n auto --dist loadfile` with pytest-xdist (MIT, for development only). The tests of one file stay together.
- Each worker keeps its compiled code in a folder of its own. Without that, workers that compile the same librosa function at once crash each other, as Cycle 292 found for the training scripts: 17 tests failed that way in the first try.

## Not in this change

Plain `pytest` works as before. The checks on Windows and macOS after a merge stay as they are.
