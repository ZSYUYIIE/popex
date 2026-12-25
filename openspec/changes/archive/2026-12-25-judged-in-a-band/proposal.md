## Why

The judge that tells played notes from echoes learned from songs as a soundfont plays them, with drums and bass 15 to 30 dB behind the piano. A band is not mixed like that. In 40 pop songs with all parts equally loud (Cycle 225) 53% of the notes the note model is sure of were played, against 60% in the pop songs of the training, and the accompaniment of whole drafts is right for 74% of its notes.

## What Changes

- The judge for a full mix also learns from pop songs whose parts are played one by one and mixed about equally loud (`played-notes-v5`, `stem-notes-onset-v36`). The judges for stems stay the same.
- The scripts that train can mix a song like a band.

## Impact

- Specs: `transcription`
- Code: `app/models/played-notes-v5.json`, `app/played_notes.py`, `scripts/train_melody_line.py`, `scripts/train_played_notes.py`
