## Why
One tap left out while tapping every beat puts every later bar a beat off, and the score does not say so (issue 996).

## What Changes
- One or two missing beats are filled in where the taps around are even and the music goes on.
- A review note names the place.
- `beat-grid-v65`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/tapped_beats.py`, `app/score_api.py`
- The saved taps do not change.
