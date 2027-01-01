## Why
Tapping every beat of a song whose parts have different time signatures wrote one time signature for the whole song (issue #1047).

## What Changes
- The parts are looked for among tapped beats as well. The first tap starts a bar, and a chosen time signature still decides.

## Impact
- Affected specs: score-drafting
- Affected code: app/score_api.py, app/beat_grid.py (`beat-grid-v68`, so chords are heard again on the new bars)
