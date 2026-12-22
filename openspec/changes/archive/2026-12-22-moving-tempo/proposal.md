## Why

In the graded test (20 songs, five levels), a song played with a human, swinging tempo has only 56% of its bar lines within 70 ms of the played ones. The tracked beats are within 50 ms, but smoothing them pushes bars up to 110 ms off: each beat is placed on a straight line through 17 beats, which cuts the corners of a tempo that moves. Every recording not made to a click goes through this step.

## What Changes

- Where the tempo moves, each grid beat lies on the best local parabola instead of a straight line, over the same beats.
- Steady recordings keep one straight line and do not change.
- The beat grid becomes `beat-grid-v7`, the score pipeline `score-pipeline-v29`.

## Impact

`app/beat_grid.py`, `app/score_pipeline.py`, tests, `README.md`, `docs/beat-grid.md`. Capability: `score-drafting`.
