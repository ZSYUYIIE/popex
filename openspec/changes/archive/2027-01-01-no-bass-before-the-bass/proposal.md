# Leave the bass part empty until a bass plays

## Why
In a song that begins with a piano or guitar alone, its low notes are written as the bass (issue 947).

## What Changes
- Low notes of a full mix that are played while drums and bass rest go to the accompaniment.
- `stem-notes-onset-v64`.

## Impact
- Specs: transcription
- Code: `app/bass_rests.py` (new), `app/transcription_pipeline.py`
