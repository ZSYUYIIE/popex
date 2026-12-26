## Why

On pop songs finished as in a studio, 10% of the chord time has the wrong chord, against 7% in plain mixes. Two causes:

- The network that weighs the chords learned only from songs whose tune stands in front of a soft band, played by a plain synthesizer.
- It takes every heard note by how loudly the note model answers. Echoes and overtones in a finished mix answer loudly. Since `played-notes-v6` every note also has a chance of having been played, which the chords do not use.

## What Changes

- A note counts for the chords by its chance of having been played. Soft notes with a chance count as well. Notes without a chance, as in some stems, count as before.
- The network also learns from bands with equally loud parts and from songs finished as in a studio, and from the third that is really played where the published chord names another (`chord-chances-v2`, `audio-chords-v13`).

## Impact

- Specs: `chord-symbols`
- Code: `app/audio_chords_pipeline.py`, `app/audio_chords.py`, `app/chord_chances.py`, `scripts/train_chord_chances.py`
