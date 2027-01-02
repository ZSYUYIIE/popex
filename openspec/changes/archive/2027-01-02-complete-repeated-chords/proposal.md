## Why
Repeated chords lose some of their notes in single strikes. In whole drafts of 30 styles only 53% of the accompaniment is found, and most of what is missing is heard in the strikes before or after (issue 1087).

## What Changes
- Every strike of the accompaniment of a full mix is held against those around it, and notes that are probably played in it too are added.
- Each keeps how likely it is, and is marked as doubtful below 80%.
- Beat, bars, key and chord symbols are told without them.
- `stem-notes-onset-v70`, with the new model `missing-notes-v1`.

## Impact
- Affected specs: transcription
- Affected code: `app/missing_notes.py`, `app/note_model.py`, `app/faint_notes.py`, `app/audio_chords_pipeline.py`, `scripts/train_missing_notes.py`, docs
- Scores made before stay as they are until a song is drafted again.
