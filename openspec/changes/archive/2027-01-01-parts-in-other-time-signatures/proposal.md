# Give each part of a song its own time signature

## Why
A song with drums whose middle part is in another time signature is written in one, so the bar lines of at least one part are wrong (issue 941).

## What Changes
- A song with drums is cut into bars of three, four, five or seven beats, all ways weighed at once.
- The score prints each time signature where it starts, and a review note names the bars.
- Moving the bar lines keeps the parts.
- The page does not list the bars of such parts as single shorter bars to remove.
- `beat-grid-v43`.

## Impact
- Specs: score-drafting
- Code: `app/sections.py` (new), `app/odd_metres.py`, `app/stops.py`, `app/beat_grid.py`, `app/score_api.py`, `app/static/app.js`
