## Why

In the last cycles PopEx learned to hear more of a full mix: the melody gained 3 to 5 points of 100 on test songs, the bass 11 to 22, the accompaniment 2 to 4. A musician who drafted a score last week is not told, and "Draft it again" says that it reuses every finished step.

## What Changes

- A score of a full mix whose transcription is older than that is marked out of date with the reason `full-lines`, and says what a new draft brings.
- Nothing is drafted by itself. The score stays readable, and corrections carry over as before.

## Impact

- `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`; capability `score-drafting`.
