## Why

A recording is called what its file was called, such as "audio_final 2", and that name stands on its card, over its notation, on the printed page and, since Cycle 157, in every download. Only filing it under a song of the library gives it a better name in downloads; the recording itself cannot be renamed.

## What Changes

- "Rename" beside the name of a recording turns it into a field. Enter or "Save" keeps the new name, Escape or "Cancel" the old one.
- `PATCH /api/jobs/{job_id}` with `{ "title" }`.

## Impact

- Specs: `recording-intake` (added requirement).
- Code: `app/library.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`. The name of the uploaded file stays on the card. No schema change.
