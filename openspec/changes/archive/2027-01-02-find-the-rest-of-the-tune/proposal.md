## Why
Where two instruments could both play the tune, a draft sometimes follows the wrong one through a whole song. Its notes are heard but stand in the accompaniment, and moving them phrase by phrase is slow (issue #1075).

## What Changes
- The musician chooses one phrase of the melody, and PopEx finds the rest by how those notes sound.
- It is one step of corrections, and PopEx's own moves are marked in the log.

## Impact
- Affected specs: score-review
- Affected code: app/tune_example.py, app/score_corrections.py, app/main.py, app/static/app.js
