# Count how surely a note is played in the tune of swing

## Why

A third of the tune of swing is missing (issue #927). The trees that choose it learned from pop songs, and how surely a note is played is left out.

## What Changes

- Over a walking bass, the chance that a note is played also counts when the melody is chosen.

## Impact

- Spec: transcription
- Code: `app/note_model.py`, `app/tune_repeats.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v62`)
