## Why

The accompaniment of a full mix now holds the notes judged as played. The accompaniment stem has the same fault: on clips of pop songs with known notes, 56% of the notes written from a perfect stem are real, and 51% when a separation leaves the other instruments 18 dB down. A musician who installs the separator, as the app suggests, now gets a more cluttered accompaniment than one who does not.

## What Changes

- A second set of trees, made from accompaniments with the rest of the song faintly behind them, judges the notes of the accompaniment stem.
- Held notes, marks, the score and its review note work as for a full mix.
- Older scores from stems are flagged until drafted again.

## Impact

- Specs: `transcription`, `score-drafting`.
- Code: `app/struck_notes.py`, `app/models/struck-notes-v2.json` (replaces v1), `app/note_model.py`, `scripts/train_struck_notes.py`, `app/score_pipeline.py`.
- Versions: `stem-notes-onset-v13`, `struck-notes-v2`. Schemas unchanged.
