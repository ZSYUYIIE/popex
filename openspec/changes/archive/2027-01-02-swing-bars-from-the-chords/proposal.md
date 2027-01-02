## Why
In swing the drums hardly tell which beat starts a bar, so some songs have every bar line on a wrong beat (issue 1112).

## What Changes
- Over a walking bass in 4/4, the chords are read for each of the four beats that may be the first, and the reading that fits best places the bar lines.
- `beat-grid-v87`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/walking_bars.py` (new), `app/walking_chords.py`, `app/score_api.py`, docs
