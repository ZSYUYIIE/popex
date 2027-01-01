## Why
Since `beat-grid-v58` PopEx writes 7/8 and 5/8 where the drums show them. A musician who knows that a song is in 7/8 cannot say so: a song without drums, or one whose repeat is not heard, can only be written in 7/4, with two bars in one and often a bar line in the middle of the real bars (issue 982).

## What Changes
- *Time signature* also offers 5/8 and 7/8. Bars that the drums show are kept; otherwise half a tracked beat is one eighth.
- A tempo set, a bar line marked or beats tapped for such a song are kept with the choice.
- With too few beats the draft says that the choice could not be written and what to do.
- The note beside a draft in 7/4 points to 7/8 instead of to a tempo.

## Impact
- Affected specs: score-drafting
- Affected code: `app/score_sources.py`, `app/score_api.py`, `app/db.py`, two options in `app/static/app.js`
- No migration. Automatic drafts do not change, so the grid version stays.
