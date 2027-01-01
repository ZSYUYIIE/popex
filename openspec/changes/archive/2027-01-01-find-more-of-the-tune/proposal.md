# Find more of the tune

## Why

Half of the tune of swing pieces is missing, while nine in ten written notes are right (issue #917). The line is chosen too strictly for music that the model does not know.

## What Changes

- Notes less likely than not get more help where nothing likelier sounds, most of it over a walking bass.

## Impact

- Spec: transcription
- Code: `app/tune_repeats.py`, `app/bass_line.py`, `app/note_model.py` (`stem-notes-onset-v58`)
