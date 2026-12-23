## Why

Without separated stems, the melody is the highest note at every moment (issue #313). In songs with piano the accompaniment often plays above the voice. On ten well-known art songs the melody line scores 42 out of 100 although the note model hears 81% of the sung notes: they are there, in the wrong line. Famous pop songs score 69.

## What Changes

- The melody of a full mix is the likeliest tune: small decision trees weigh each note's loudness, length, attack, register and neighbours, and the likeliest set of notes that do not clash is the line (`melody-line-v1`).
- The highest note is kept where too few notes are heard to compare.
- Notes that are not picked stay in the chords line. Nothing heard is dropped.
- The line is called the melody of the full mix, no longer its top line. `stem-notes-onset-v11`; older scores of a full mix are flagged `mix-melody`.

## Impact

`app/melody_line.py` and `app/small_trees.py` (new), `app/models/melody-line-v1.json` (new), `app/note_model.py`, `app/drum_voices.py`, `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/score_construction.py`, `app/pitched_part_inference.py`, `app/main.py`, `app/static/app.js`, `scripts/`, tests, documentation, `THIRD_PARTY_NOTICES.md`. Capability: `transcription`. Recordings with separated stems are not affected.
