## Why

Without separated stems the melody is picked from all notes of the recording. On 24 pieces with printed music, 17% of the true melody notes are heard but written among the chords, and 16% of the written melody belongs to another instrument. The model weighs how loud, long and high a note is and how it is struck, but not what it sounds like. A listener follows a voice above all by its tone.

## What Changes

- Every note's tone is measured: its colour, how it fades, how its pitch wavers.
- The melody model also asks how much a note sounds like the notes that already look like the tune, and like the rest of the song. It is trained anew, with sung tunes and with tunes played on the instrument of the chords.
- Older drafts of a full mix are marked out of date.

## Impact

- Specs: `transcription`.
- Code: new `app/note_tones.py`, `app/models/melody-line-v2.json` (replaces v1), `scripts/made_up_singer.py`; `app/melody_line.py`, `app/note_model.py`, `scripts/train_melody_line.py`, `scripts/train_struck_notes.py`, version `stem-notes-onset-v15`, stale reason `melody-tone`.
- One or two seconds more per song. Recordings with separated stems are not affected.
