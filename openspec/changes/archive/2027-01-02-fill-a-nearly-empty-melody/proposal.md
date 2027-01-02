## Why
In some songs the melody is nearly empty although its notes are heard (issue 1114).

## What Changes
- As long as the tune sounds for less than 35% of a full mix, less likely notes are let in step by step, up to a limit.
- `stem-notes-onset-v71`.

## Impact
- Affected specs: transcription
- Affected code: `app/melody_line.py`, `app/note_model.py`, docs
