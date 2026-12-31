## Why

The drum part has only the seven broad voices that PopEx can tell apart (#880). A musician who hears a clap, a ride or a floor tom cannot write it, although the drum package asks for toms, ride and crash, claps and auxiliary percussion.

## What Changes

- A drum hit can be written or corrected as high tom, floor tom, side stick, hi-hat with the foot, ride cymbal, hand clap, tambourine, shaker or cowbell.
- Each has its own place and notehead on the percussion staff, General MIDI sound, name and playback sound.
- Drafts keep the broad voices. A draft that names one of the new sounds is refused.

## Capabilities

### Modified Capabilities

- `score-review`: more drums and percussion can be written.

## Impact

`app/score_construction.py`, `app/score_pipeline.py`, `app/score_audio.py`, `app/static/app.js`, tests, docs, README. Saved predictions do not change. An older PopEx cannot read a correction log with the new sounds.
