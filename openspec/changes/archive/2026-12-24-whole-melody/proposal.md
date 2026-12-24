## Why

Without separated stems 73 to 81% of the melody is found, and the rest is seldom unheard: 10 to 15% of its notes are heard and written as accompaniment. Two rules lose most of them. When a melody note rings on into the next one, in a hall or under a chord that holds the same pitch, the two were taken for rivals and one was dropped, although both looked like the tune. And short notes, or a tune on an octave of its accompaniment, were never looked at.

## What Changes

- The line may go on while its last note rings, at a price. The earlier note then ends where the next begins.
- Notes from 60 ms on, and notes that could be overtones, are judged with all others.
- The model is trained again on this wider choice, with more songs, and without any song PopEx is tested on (`melody-line-v3`).

## Impact

- `app/melody_line.py`, `app/note_model.py`, `app/models/melody-line-v3.json`, `scripts/train_melody_line.py`; `stem-notes-onset-v25`; capability `transcription`. Older scores stay as they are until drafted again.
