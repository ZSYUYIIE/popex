## Why

In drafts of 40 songs finished as in a studio only 51% of the accompaniment is written, and 28% of the tune is not in the transcription. Of these tune notes the note model misses hardly any: 2 in 28 leave no trace. 13 lie below one of its two limits. Typical is a clear attack (0.46, limit 0.25) whose sound is then covered by the band (0.19, limit 0.20).

## What Changes

- In a full mix the second hearing asks less of how surely a note sounds on (0.15 instead of 0.20). The stems keep their limit.
- The judge of a full mix learns which of these notes were played (`played-notes-v7`), from more songs, some of them sung, and from instruments that play alone.
- The tune can use them as before (`stem-notes-onset-v43`). Its own model stays: learning it anew from these notes was tried and brought nothing.
- The scripts play a song for the judge and for the tune in the same way.
- Three requirements still said that soft notes do not count for the chord symbols. Since Cycle 241 they count by their chance.

## Impact

- Specs: `transcription`
- Code: `app/faint_notes.py`, `app/note_model.py`, `app/models/`, `scripts/train_played_notes.py`, `scripts/train_melody_line.py`
