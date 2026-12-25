## Why

A draft marks notes as "low confidence" so that a musician knows where to look first. Measured on 96 songs with known notes, the mark does not do that: from a full mix, 65% of the chord notes carry it and 81% of those are right; in the melody it finds wrong notes no better than chance. It follows how loud a note is heard, and soft notes are often right.

PopEx also judges how likely each note was played, to leave out overtones. That judgement tells right from wrong far better (in the melody 0.95 against 0.53, where 0.5 is chance) and means what it says.

## What Changes

- A note is marked "doubtful" when its chance of having been played is low, whatever its loudness. The chance is kept in the transcription.
- Less than half as many notes are marked, except in a voice stem, and a marked note is about twice as likely to be wrong, in the melody of a mix thirteen times.
- A note the musician corrects is not doubtful any more.
- Older scores say that drafting again marks the right notes.

## Impact

- Affected specs: transcription
- Affected code: `app/note_model.py`, `app/score_api.py`, `app/score_construction.py`, `app/score_pipeline.py`, `app/score_corrections.py`, `app/main.py`, `app/static/app.js`
- The notes themselves, their confidence and everything built on it stay as they are.
