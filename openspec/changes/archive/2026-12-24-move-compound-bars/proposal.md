## Why

When beat 1 is in the wrong place, a musician can move all bar lines, but not in 6/8 or 12/8. There the score says that beat 1 is not confirmed and offers nothing to do about it. Since songs in threes are written in 12/8 without being asked, more scores have this problem: one of 18 test songs starts every bar half a bar late.

## What Changes

- The bar lines of 6/8 and 12/8 can be moved by whole beats of three eighths. The buttons name the eighths, because musicians count such bars in different ways.
- A bar line that was set before the time signature became 6/8 or 12/8 is kept as well.
- The note about an unconfirmed beat 1 says so in these bars too.

## Impact

- `app/beat_grid.py`, `app/score_api.py`, `app/main.py`, `app/static/app.js`; `beat-grid-v18`, `score-pipeline-v52`; the bar line choice of the API has a new field `eighthsPerBeat`; capability `score-drafting`.
