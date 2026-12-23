## Why

A beat tracker can follow the off-beats of a song from start to end. Every bar line is then half a beat late, and no setting repairs it: "Bar lines" moves by whole beats only. Schubert's "Ave Maria" is drafted that way (#314), and so are 8 of 99 public-domain songs in a new benchmark.

## What Changes

- In music without drums, the bars are looked for on the tracked beats and half a beat later, and move when they fit the music clearly better there.
- A bar line the musician set decides between the two.
- The score says when the beat was moved. Older scores without drums are marked out of date.

## Impact

- Specs: `score-drafting`.
- Code: `app/bar_path.py`, `app/beat_grid.py` (`beat-grid-v11`), `app/score_api.py`, `app/score_pipeline.py` (`score-pipeline-v36`), `app/main.py`, `app/static/app.js`.
- Not in scope: recordings with drums, where the snare already settles this, and a beat that slips by half in the middle of a song.
