# Find a bass that guitars an octave above hide

## Why

In metal the guitars play the line of the bass an octave above it. The note model hears only them, so 30% of the bass notes are found and a third of the written ones are wrong (issue #921).

## What Changes

- Where a song hides its bass, the trees for deep notes look for the notes from E1 to E2 as well.
- The guitar notes that stood in the bass line move to the chords.

## Impact

- Spec: transcription
- Code: `app/deep_bass.py`, `app/note_model.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v60`)
