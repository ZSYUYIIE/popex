## Why
Funk with many ghost notes is written at the right tempo with every beat a sixteenth or half a beat aside (issue 1103).

## What Changes
- At the end of beat tracking, the beats move to another sixteenth where only that one makes likely bars.
- A note on the score says so.
- `beat-grid-v83`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/score_api.py`, `app/groove_bars.py`, docs
