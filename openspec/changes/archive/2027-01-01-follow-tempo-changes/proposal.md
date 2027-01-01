# Follow a song through a change of tempo

## Why
A song with drums that goes on at another tempo is followed at one, so the bar lines of at least one part are often wrong (issue 939).

## What Changes
- The place and size of a change of 4% or more are found from how the song repeats itself, for changes at once and over some seconds.
- Beats and bars are looked for in the song stretched to one tempo and get their real times back.
- A review note names the place.
- `beat-grid-v42`.

## Impact
- Specs: score-drafting
- Code: `app/tempo_changes.py` (new), `app/stops.py`, `app/chosen_tempo.py`, `app/score_api.py`
