# Hear songs full of sevenths

## Why

In music for one guitar the sevenths are in the tune, where PopEx does not look for them, and in fusion chords come without their root (issue #913). Whole symbols are right 21% and 70% of the time.

## What Changes

- A song most of whose chords have a seventh is read as over a walking bass.
- Where that reading names the same roots and mostly sevenths, its sevenths are taken.
- A seventh that is not heard is not written.

## Impact

- Spec: chord-symbols
- Code: `app/walking_chords.py`, `app/audio_chords.py` (`audio-chords-v16`)
