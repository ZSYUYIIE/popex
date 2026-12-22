## Why

Beat 1 comes from the kick and snare alone. In most rock and pop the kick plays beats 1 and 3 alike, so the drums cannot say which of them starts the bar, and the grid then starts on the first tracked beat, ignoring even that the snare marks beats 2 and 4. On generated songs with exact references, main starts no bar on beat 1 in a funk song and a 6/8 song (0%), and with them the chords per bar are wrong (6/8: 33% of bars have a chord). Where it is right, bass notes misheard as kicks often tip the balance, so a better drum detector makes three more songs wrong.

The transcribed notes already hold the missing evidence: chords and bass change on beat 1.

## What Changes

- Beat 1 is found from the kick and snare together with where the harmony changes.
- Without drums, the harmony alone can find it, with a review note asking to check it.
- When nothing settles it, bars start on the likeliest beat, which agrees with the backbeat, instead of the first tracked one. The score still says it is unconfirmed.
- `beat-grid-v4`, `score-pipeline-v25` and score schema 18 (two new values of `barPhaseSource`). Older scores with notes are flagged `bar-start`.

## Impact

`app/beat_grid.py`, `app/score_api.py`, `app/score_artifacts.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, documentation. Drafting again hears the chords on the new bars.
