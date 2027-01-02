## Why
Taps that come 0.15 to 0.25 s late, as through wireless headphones, were often moved to the notes half a beat away (issue #1063).

## What Changes
- The first tap of every bar counts more when the common delay is looked for, where more is struck on it than on the other beats.

## Impact
- Affected specs: score-drafting
- Affected code: app/tapped_beats.py, app/score_api.py, app/beat_grid.py (`beat-grid-v74`)
