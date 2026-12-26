## Why

The melody is the weakest part of a draft. On pop songs finished as in a studio 82% of its notes are right and only 55% of the played ones are written. Most of the missing ones are heard, but the trees that pick the tune do not trust them: they have only heard plain synthesizer sound, where neighbouring notes stay clear and a voice is not compressed. Their judge of which notes are played already knows studio sound (Cycle 236); the choice of the tune does not.

## What Changes

- The melody model also learns from pop songs finished as in a studio, and from more songs of every other kind (`melody-line-v6`, `stem-notes-onset-v42`).
- Its trees are larger.

## Impact

- Specs: `transcription`
- Code: `app/models/melody-line-v6.json`, `app/melody_line.py`, `scripts/train_melody_line.py`
