## Why

In the graded test (20 songs, five levels), the full mix's bass line is right for only 49% of its notes. The pitches are mostly found: 70 to 100% of the bass notes have a match within 200 ms, but only about half within 50 ms. The note model reports starts up to 150 ms late or early, most of all for low notes, and such a start is written on the wrong part of the beat.

## What Changes

- Every note's start moves to where its own pitch is struck in the audio, near the start the model reported. A start without a clear attack stays.
- Two notes of one pitch on the same attack become one.
- In a full mix, a weaker note struck together with another one on one of its harmonics is not the melody; it stays among the chords.
- Transcription becomes `stem-notes-onset-v7`. Older scores with notes are flagged `note-attacks`, with a way to draft again.

## Impact

`app/note_model.py`, `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/note-model.md`. Capability: `transcription`.
