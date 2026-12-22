## Why

In the graded test (20 songs, five levels), a melody drafted from separated stems loses about half its notes. Vocals and bass are reduced to one line, and `one_line` in `app/note_model.py` treats every overlap of more than 30 ms as two notes competing: it drops the weaker. A sung or legato note usually still rings when the next begins, so every second note of a phrase is dropped.

## What Changes

- A note that still rings when the next begins no longer competes with it. Both stay, and the earlier ends where the next begins.
- The later note counts as the next one when it starts at least 60 ms later and is about as strong and outlasts the earlier, or is stronger and starts well into it, or overlaps little.
- Faint overtones inside a long bass note still lose.
- Transcription becomes `stem-notes-onset-v6`. A score drafted from stems by an older version is flagged `legato-lines`, with a way to draft again.

## Impact

`app/note_model.py`, `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/note-model.md`. Capability: `transcription`.
