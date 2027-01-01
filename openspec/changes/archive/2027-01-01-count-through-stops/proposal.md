# Count a song that stops as its groove goes on

## Why

After a silence of a few seconds the bar lines are often wrong on one side of it (issue #935). The beat tracker assumes an even beat through the silence and bends the beats beside it.

## What Changes

- The beat is followed anew after a silence.
- While beats and bars are looked for, the silence gets the length at which the groove goes on in whole bars. Times in the score stay those of the recording.
- Half a bar more or less costs little where the music goes on.
- A review note names the place.

## Impact

- Spec: score-drafting
- Code: `app/stops.py`, `app/analysis.py`, `app/chosen_tempo.py`, `app/half_bars.py`, `app/beat_grid.py` (`beat-grid-v40`), `app/score_api.py`
