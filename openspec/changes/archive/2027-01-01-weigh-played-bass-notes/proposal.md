# Weigh how likely a bass note is played

## Why

In swing, fusion and guitar music a quarter to a third of the bass notes are heard and then left out of the bass line (issue #919). The trees for the bass learned from pop songs and are unsure of other basses.

## What Changes

- The bass line of a full mix also weighs the chance that a note is played and no echo.
- A bass walks from 1.5 notes a second on, 1.2 before, because more bass notes are found.

## Impact

- Spec: transcription
- Code: `app/bass_line.py`, `app/note_model.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v59`)
