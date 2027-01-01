# Put back a beat that glides onto the sixteenth beside it

## Why

Over running sixteenths the followed beat can glide a sixteenth to the side for some bars. The bar lines there are a quarter of a beat off (issue #923).

## What Changes

- The groove of every eight beats is compared with that of the whole song, and the beat is put back where it lies.
- A review note says so.

## Impact

- Spec: score-drafting
- Code: `app/sixteenth_slip.py`, `app/score_api.py`, `app/beat_grid.py` (`beat-grid-v39`)
