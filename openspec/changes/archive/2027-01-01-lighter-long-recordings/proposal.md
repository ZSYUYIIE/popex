# Draft long recordings in less memory

## Why

Drafting 29 dense minutes takes 4.1 GB at the peak (issue #686), so a computer with 4 GB may stop PopEx in the middle. The bass step also reads the same spectrum again for every note, which took about two minutes.

## What Changes

- The chord, drum, note and applause steps work on a stretch of time at a time.
- The bass step reads each spectrum once per pitch.

## Impact

- Spec: score-drafting
- Code: `app/audio_chords.py`, `app/mono_audio.py`, `app/note_model.py`, `app/applause.py`, `app/bass_strikes.py` and others. No version changes, as no result changes.
