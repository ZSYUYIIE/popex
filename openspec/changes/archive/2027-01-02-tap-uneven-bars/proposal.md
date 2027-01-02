## Why
In a part in 7/8 or 5/8 that the musician set, every tap counted as a quarter. Such bars are tapped unevenly, so all bars after the first one were in the wrong place (issue #1057).

## What Changes
- Inside such a part a tap can stand for one to four eighths, and each bar starts with a tap.
- Even quarters tapped through the bars are read as before.

## Impact
- Affected specs: score-drafting
- Affected code: app/tapped_beats.py, app/score_api.py, app/beat_grid.py (`beat-grid-v72`)
