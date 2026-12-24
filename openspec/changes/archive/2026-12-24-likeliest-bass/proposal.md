## Why

Without separated stems the bass line is the lowest note at every moment, and 81 to 86 of 100 are right in pop songs, 62 to 73 in graded pieces. What is missing was mostly heard: 5 to 14% of the notes were left out for being short or an octave above another note, and 4 to 5% were joined to the note before them. That second loss is new knowledge: the step that finds repeated bass notes first joined all repeats and could not separate each of them again. On the pop sets measured here it cost more than it gained.

## What Changes

- The bass is the likeliest line of low notes, judged by the signs that already tell the tune, with trees of its own (`bass-line-v1`).
- Where that line repeats a note, it is struck again, unless that is quite unlikely; a kick drum can break a held note in two. New strikes inside held notes are still added.
- With too few notes to compare, the lowest one is kept as before.

## Impact

- New `app/bass_line.py`, `app/models/bass-line-v1.json`, `scripts/train_bass_line.py`; `app/bass_strikes.py`, `app/melody_line.py`, `app/note_model.py`; `stem-notes-onset-v26`; capability `transcription`. Older scores stay as they are until drafted again.
