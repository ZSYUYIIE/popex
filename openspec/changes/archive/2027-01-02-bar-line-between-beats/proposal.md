## Why
A bar line set between two beats, where every second bar of 7/8 or 5/8 starts, made a song lose its parts (issue #1051).

## What Changes
- In a song with a part in 7/8 or 5/8 a bar line can lie between two beats, and the parts keep their time signatures.

## Impact
- Affected specs: score-drafting
- Affected code: app/score_api.py, app/beat_grid.py (`beat-grid-v70`)
