## Why

In the graded test, three beginner songs without drums (piano, strummed guitar, a slow waltz) get 84, 68 and 51 invented drum hits when they are drafted from separated stems. The drums stem of such a song is faint but never silent, and plucks that leak into it pass for drums. The check for a steady drum part, which keeps a full mix clean, skips stems.

## What Changes

- A drums stem at least 15 dB quieter than the recording has to show a steady drum part. Without one, no drums are written and the transcription says why. A louder drums stem keeps every hit.
- `stem-notes-onset-v5`, so drafting again hears the drums anew.

## Impact

`app/audio_levels.py` (new), `app/percussion_transcription.py`, `app/transcription_pipeline.py`, tests, documentation.
