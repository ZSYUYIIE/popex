## Why

Without drums, a song in 6/8 whose quarter notes are tracked is often written in 3/4: 10 of 18 pop songs in threes. The one rule for it reads only the bass, counts from raw tracker beats that slip, and takes a bass pickup for a sign against 6/8.

## What Changes

- Once the bars are found, the notes on each eighth of the bar are counted, and twelve weights fitted on 507 published songs tell 6/8 from 3/4.
- It also finds bars that start an eighth away from the tracked beat, and keeps the bars that follow a player who stretches time.
- It also corrects a waltz that the old signs took for 6/8, such as Schubert's *Der Lindenbaum*.
- A time signature, beats or a tempo that the musician gave decide, as before.

## Impact

- New `app/six_eight.py` and `scripts/fit_six_eight.py`; `app/score_api.py`, `app/beat_grid.py`; `beat-grid-v19`, `score-pipeline-v53`; capability `score-drafting`. No schema changes. Older scores stay as they are until drafted again.
