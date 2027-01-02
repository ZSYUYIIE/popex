## Why
The marks for doubtful notes find 4% of the wrong notes of a melody, and four of five marked bass notes are right (issue 1085). They go by how likely a note is played at all, but a wrong note of a melody is mostly one that another instrument plays.

## What Changes
- Notes of the melody and the bass of a full mix are marked by how likely they belong to their line.
- That chance is kept as `lineChance` beside `playedChance`.
- `stem-notes-onset-v69`.

## Impact
- Affected specs: transcription
- Affected code: `app/note_model.py`, `app/bass_line.py`, docs
- Scores made before keep their marks until a song is drafted again.
