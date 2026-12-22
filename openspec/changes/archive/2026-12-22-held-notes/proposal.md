## Why

In the graded test (20 songs, five levels), melodies on a choir sound and a violin are written with about twice as many notes as they have: a 1.6 second note becomes four or five short ones of the same pitch. Vibrato and a swelling voice make the note model's activation dip, and each dip starts a new note. Real singing wavers in the same way.

## What Changes

- A note that follows one of its own pitch at once continues it, unless the note model clearly hears it struck again. The limit is highest for sung lines and lower for bass and accompaniment, where repeats are common.
- The chords of a full mix stay as heard.
- Transcription becomes `stem-notes-onset-v8`. Older scores with notes are flagged `held-notes`, with a way to draft again.

## Impact

`app/note_model.py`, `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/note-model.md`. Capability: `transcription`.
