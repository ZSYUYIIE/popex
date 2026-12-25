## Why

On pop songs finished as in a studio (rooms, amplifiers, tone controls, compression) the accompaniment is the weakest part of a draft: 62% of its notes are right and 47% of the played ones are written, against 78 and 72% of the same songs played plainly. The trees that judge which notes are really played have only ever heard plain synthesizer sound.

## What Changes

- The judge of the full mix also learns from 400 pop songs finished as in a studio (`played-notes-v6`, `stem-notes-onset-v39`).
- In a recording of one voice or instrument alone, a note counts as at least as likely played as the overtone that sounds with it. Otherwise the new judge could doubt a low note and keep its overtone.
- The studio of the measuring and training scripts leaves drums their highs and does not double them, as no studio would.

## Impact

- Specs: `transcription`
- Code: `app/models/played-notes-v6.json`, `app/played_notes.py`, `app/single_line.py`, `scripts/studio.py`, `scripts/train_played_notes.py`, `scripts/train_melody_line.py`, `scripts/measure_pop_songs.py`
