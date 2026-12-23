## Why

A bass often repeats one note through a bar. In a full mix PopEx writes such repeats as one long note: in 32 well-known pop songs that is 12 to 16% of all bass notes, by far the largest group of missing ones. The rhythm of the bass, and of its tablature, is lost. The note model hears half of the repeats as separate pieces, but joins them again, because the same pieces appear when a kick shakes a held note. Its own attack signal cannot tell the two apart: at a level that finds most repeats it finds four false ones for every true one.

## What Changes

- Every conceivable new attack inside a held bass note is weighed: how the note's own harmonics rise and dip, what happens between them, and whether the bass is struck at the same place a beat, half a bar and a bar away.
- Older drafts of a full mix are marked out of date.

## Impact

- Specs: `transcription`.
- Code: new `app/bass_strikes.py`, `app/models/bass-strikes-v1.json`, `scripts/train_bass_strikes.py`; `app/note_model.py`, version `stem-notes-onset-v16`, stale reason `bass-strikes`.
- About a second more per song. Separated bass stems stay as they are: 95% of their notes are right already, and the same method gained nothing there.
