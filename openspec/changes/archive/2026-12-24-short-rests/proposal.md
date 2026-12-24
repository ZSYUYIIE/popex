## Why

Players leave a small gap before the next note. In lines on sixteenths the draft wrote it as a sixteenth rest, so the draft of a real country song has one after a quarter of its melody notes, and the rhythm is hard to see among the rests. In 400 public-domain songs of the OpenScore Lieder Corpus about 1% of the sung notes and up to 4% of the piano's notes have a sixteenth rest after them.

## What Changes

- In a line on sixteenths, a note lasts until the next note of its line where only a sixteenth lies between them.
- A note held a sixteenth past a beat, before a rest, ends on the beat. In those songs 0.1% of the notes are printed that way, in the drafts of eight real recordings 1.2% were.
- A gap that starts on a beat stays, since a tie would take the place of the rest. Triplet beats are left alone.
- `score-pipeline-v48`; older scores with notes are marked with the reason `short-rests`.

## Impact

- Affected specs: score-drafting
- Affected code: `app/score_construction.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`
- Raw notes and their times are unchanged. The number of lengths that differ from what was played, which the score reports, includes these notes.
