## Why

A separated stem is never empty: where its instrument rests, the others remain faintly audible, and the note model hears them as clearly as real notes. In 44 test songs with known notes and simulated stems, 16 of them well-known pop songs, 749 of 1253 false vocal notes and 313 of 492 false bass notes come from such leaks. A singer's rest is filled with notes nobody sang.

## What Changes

- A note is left out when, where it starts, its stem is far below its own usual level and another stem is clearly louder. A quiet passage the instrument plays alone stays.
- Notes in near silence, such as after the music ends, are left out from stems and from the full mix.
- The transcription counts what was left out.
- Transcription becomes `stem-notes-onset-v9`. Older scores from stems are flagged `leaked-notes`, with a way to draft again.

## Impact

`app/stem_levels.py`, `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/note-model.md`. Capability: `transcription`.
