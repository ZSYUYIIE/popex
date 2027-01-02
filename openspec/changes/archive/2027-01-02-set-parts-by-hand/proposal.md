## Why
A part in another time signature is only looked for in songs with drums, and not always found. The musician could not set it (issue #1053).

## What Changes
- The musician sets from which bar on the song is counted in 2/4, 3/4, 4/4, 5/4, 6/4, 7/4, 5/8 or 7/8, up to the next change.
- Parts found by PopEx stay beside the one that is set. A change can be removed, and all of them move with the bar lines.

## Impact
- Affected specs: score-drafting
- Affected code: app/main.py (`/score/parts`), app/score_api.py, app/score_sources.py, app/sections.py, app/stops.py, app/static/app.js, app/beat_grid.py (`beat-grid-v71`)
