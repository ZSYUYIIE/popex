## Why

In music without drums, PopEx picks one place in the bar for the whole recording. A beat tracker that follows a pianist loses a beat where the player slows down, and from there every bar line is wrong. On twelve piano pieces with published sheets, 35% of the drafted bar lines were right and 38% of the printed ones were found (#311). Two-beat bars were never heard either, so 2/4 songs were always drafted in 4/4 (#312).

## What Changes

- Every tracked pulse gets a chance of starting a bar, from small decision trees that compare the harmony, low notes and long notes around it.
- The bars are the likeliest path through the pulses. Where the tracker slipped, one bar takes a pulse more or less and is divided evenly.
- The path can also hear bars of two, and 6/8 followed in eighths.
- The score says in how many bars the beat slipped, and older scores without drums are marked out of date.

## Impact

- Specs: `score-drafting`.
- Code: `app/bar_path.py`, `app/models/bar-starts-v1.json`, `scripts/train_bar_starts.py` (new); `app/metre_from_notes.py`, `app/beat_grid.py`, `app/score_api.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`.
- Versions: `beat-grid-v10`, `score-pipeline-v35`. The score schema stays 22.
- Not in scope: recordings with drums, and pieces where the tracker loses the pulse itself.
