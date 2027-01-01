# Read chords over a walking bass

## Why

A jazz pianist leaves the root to the bass, and PopEx writes the chord on the third instead: Fmaj7 for Dm9 (issue #911). Whole symbols in swing are right 40% of the time.

## What Changes

- In a song whose bass walks, the root is read from the bass on the first beat and the kind from the thirds and sevenths above it.
- Half-diminished chords (`m7b5`) are written there.
- Songs without a walking bass keep their chords.

## Impact

- Spec: chord-symbols
- Code: `app/walking_chords.py`, `app/audio_chords.py` (`audio-chords-v15`)
