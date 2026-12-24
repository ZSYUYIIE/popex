## Why

The melody is what a musician reads first. From a full mix 17% of its notes are missing in famous pop songs and 8% of the written ones are wrong. Two thirds of the missing notes were heard, but written in the accompaniment. The choice of the tune does not know how likely a note is played at all, which PopEx has been able to tell since `played-notes-v1`, and it never sees the soft notes of the second hearing.

## What Changes

- The chance that a note is played counts in the choice of the tune.
- Soft notes with a chance of at least one in five may be notes of the tune. Those that are chosen carry the mark of soft notes, so beat, bars, chords and key are told without them.
- Each note is also compared with the same pitch elsewhere in the song and with the likely notes just before and after it.
- The trees are made anew from 594 songs (`melody-line-v4`).

## Impact

- `app/melody_line.py`, `app/note_model.py`, `app/faint_notes.py`, `scripts/train_melody_line.py`, `app/models/melody-line-v4.json`; `stem-notes-onset-v28`; capability `transcription`. The bass line and everything from separated stems stay as they are. Older scores of a full mix are marked out of date (`full-lines`).
