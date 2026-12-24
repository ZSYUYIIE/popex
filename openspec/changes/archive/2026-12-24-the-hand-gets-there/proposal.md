## Why

Guitar tablature gives every note a fret, however little time the hand has to get there. When the accompaniment holds one stray high note, the hand is sent to fret 15 and back within a beat, and the chord around it is fingered up there too. In 60 drafts with the accompaniment as the guitar line, the hand has to leap more than four frets in less than 0.4 seconds at up to 2.8% of the chords: about once in five bars.

## What Changes

- A leap costs more the less time there is for it.
- The highest or the lowest note of a chord, or a single note, may stay without a fret where the hand cannot get to it and back in time. It keeps its place on the staff with the status `unplayable`, and the review says how many there are.
- With enough time every note still gets a fret.
- `tab-fingering-v2`, `score-pipeline-v55`. Older scores with a guitar line are marked with the new reason `guitar-reach`.

## Impact

- Affected specs: tablature
- Affected code: `app/tablature.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`
