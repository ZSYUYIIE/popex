## Why

Drafts are full of rests that nobody plays. The accompaniment of a pop song has 3.9 rests in a bar, where printed piano parts have 1.3. The end of a note is heard too early: in four sets of songs with known notes, where a draft has a gap of up to a beat between two notes of a line, the real note was nearer to lasting until the next one in 69 to 97 cases of 100. Until now only gaps of a sixteenth were closed.

## What Changes

- A note is held until the next of its line starts, across a gap of at most a beat, but not over a bar line and not into a triplet. Longer gaps stay rests.
- In the notation each hand of the accompaniment does the same with its chords.
- A length set by the musician stays, and so do the times that were heard.
- `score-pipeline-v54`; older scores with notes are marked `short-rests`.

## Impact

- Affected specs: score-drafting
- Affected code: `app/score_construction.py`, `app/score_corrections.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`
