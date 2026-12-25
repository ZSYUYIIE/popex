## Why

On pop songs finished as in a studio 71% of the written bass notes are right, against 91% of the same songs played plainly. Most of the wrong ones are repeats that nobody played (19% of the notes) or starts beside the true one (11%), not wrong pitches: a compressor lets a held bass swell after every kick. The models that pick the bass and its strikes have only heard plain synthesizer sound with the drums far behind.

## What Changes

- Both bass models also learn from songs with all parts about equally loud and from songs finished as in a studio (`bass-line-v2`, `bass-strikes-v2`, `stem-notes-onset-v40`), and the strikes also from art songs. All songs PopEx is tested on are left out; up to now the strikes had learned from some of them.
- A repeat that the bass line already has stays from a chance of 40% on instead of 20%.

## Impact

- Specs: `transcription`
- Code: `app/models/bass-line-v2.json`, `app/models/bass-strikes-v2.json`, `app/bass_line.py`, `app/bass_strikes.py`, `scripts/train_bass_line.py`, `scripts/train_bass_strikes.py`
