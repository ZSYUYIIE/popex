# Do not invent a slipped beat where the drums enter

## Why
In swing whose drums enter late, a bar one beat too long or too short is invented near that place, and the bar lines on one side of it are wrong (issue 945).

## What Changes
- A bar with one beat less or more in a song with drums needs half as much evidence again.
- `beat-grid-v44`.

## Impact
- Specs: score-drafting
- Code: `app/half_bars.py`
