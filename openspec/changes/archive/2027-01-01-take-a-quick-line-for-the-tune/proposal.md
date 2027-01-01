# Take a quick line over a bass for the tune

## Why

In music for one guitar over bass and drums nearly all notes are heard, but only a third of them reach the melody (issue #915).

## What Changes

- Where one quick line alone plays above the bass, it is the melody.
- Chords are then read from that line in full.

## Impact

- Spec: transcription
- Code: `app/single_line.py`, `app/note_model.py` (`stem-notes-onset-v57`), `app/walking_chords.py` (`audio-chords-v17`)
