## Why

Nearly half of the drafts open with a bar of rests: 51 of 105 pop and graded test songs. The recording begins with half a second of silence, and the grid of bars starts at the start of the file, so the silence gets a bar of its own, often with a chord symbol above it. No printed sheet does that, and "bar 5" in the draft is bar 4 for the band.

## What Changes

- Bar 1 is the bar in which the first written note or drum hit lies. An upbeat still opens in the bar before the first full one, with its rests.
- The bar lines themselves, and what the musician set, stay where they are.
- Older scores are marked out of date, with the advice to draft again if they open with an empty bar.

## Impact

- Specs: `score-drafting`.
- Code: `app/beat_grid.py` (`beat-grid-v15`), `app/score_api.py`, `app/score_pipeline.py` (`score-pipeline-v45`, reason `first-bar`).
- Scores without a beat to follow keep their constant tempo from the start of the file.
