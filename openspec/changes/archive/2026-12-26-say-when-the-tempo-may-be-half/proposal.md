## Why

Without drums, 7 of 40 measured pop songs are written twice as fast as they are counted, and the draft does not say that this may be so. PopEx knows when it is unsure: it only halves the tempo when the slower way of counting leads clearly, and is silent below that.

## What Changes

- Where the slower way is right about every other time (at least 0.22 times the chance of the tracked one), a review note names both tempos and the setting that changes it.
- The saved score has `timing.slowerTempoBpm`, half of its tempo or nothing (document schema 28, `score-pipeline-v63`).
- The Tempo line under How the song is counted says "Or perhaps 58", and offers Half as fast first.

## Impact

- Capability: `score-drafting`
- Code: `app/pulse_level.py`, `app/bar_path.py`, `app/score_api.py`, `app/score_pipeline.py`, `app/score_artifacts.py`, `app/static/app.js`
- What is written does not change. Earlier scores stay readable and are not marked out of date.
