## Why

A graded test of 20 original songs in five levels of difficulty, each drafted from the full mix and from separated stems, shows tempo as the worst single failure. The beat tracker counts the eighths of slow songs as beats: a 70 bpm ballad is written at 140 and an 82 bpm song at 162, so no bar starts where it should and every rhythm is doubled. The ballad is an easy song.

## What Changes

- When nothing plays between the tracked beats and the bar takes eight of them, every other beat is dropped. The snare says so with drums, the length of the chords without.
- The review notes name the tempo that was read first.
- `beat-grid-v5`, so drafting again hears the chords on the right bars, and `score-pipeline-v27`. Older scores tracked at 110 beats per minute or more are flagged `beat-level`.

## Impact

`app/beat_grid.py`, `app/score_api.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, documentation. The saved analysis keeps the tracked beats.
