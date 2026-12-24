## Why

Some drummers do not mark the bar: a kick on every beat and a snare between them sound the same on every beat. When kick, snare and bass leave the bar's length open, the score took it from how loud the tracked beats are. On a new set of 24 pop songs this wrote one song in 4/4 as a waltz, with a confidence of 0.12, so 29% of its bar lines were right and a third of its notes stood in the right place.

The notes of the same song say four beats with near certainty: the harmony changes and the long notes begin there. That evidence is already used, but only for music without drums.

## What Changes

- Where the drums and bass leave the beats per bar open, the notes decide when they are at least 70% sure.
- Loudness alone no longer makes a song with drums a waltz when its confidence is below 0.25; 4/4 is assumed and the score says so.
- `beat-grid-v16` and `score-pipeline-v46`; older scores with drums are marked with the reason `open-meter`.

## Impact

- Affected specs: score-drafting
- Affected code: `app/score_api.py`, `app/score_pipeline.py`, `app/beat_grid.py`, `app/main.py`, `app/static/app.js`
