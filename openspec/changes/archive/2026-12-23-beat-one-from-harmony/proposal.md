## Why

On 16 well-known pop songs with trustworthy bar lines (POP909 arrangements played as audio), 5 are drafted from the full mix with every bar starting on beat 3. Kick and chords repeat every half bar in such songs. The harmony still tells the halves apart, but the app ignores it unless one half changes over 40% more, and small miscounts of the kick decide instead, sometimes with a claim of confidence.

## What Changes

- In 4/4, the strong beats are found first, then the harmony decides which of the two starts the bar, with weights fitted on 615 stretches of real pop songs.
- A kick counts only when it is clearly uneven.
- Beat 1 is called confirmed only at a chance of 88% or more.
- The beat grid becomes `beat-grid-v8`, the score pipeline `score-pipeline-v30`.

## Impact

`app/beat_grid.py`, `app/score_pipeline.py`, tests, `README.md`, `docs/beat-grid.md`, `THIRD_PARTY_NOTICES.md`. Capability: `score-drafting`.
