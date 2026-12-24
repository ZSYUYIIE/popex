## Why

The accompaniment is the least surely heard line. Part of the reason is how a stereo recording becomes the one channel that the note model hears: left and right are added, and what the two sides hold in opposite phase is weakened or lost. That is the sound of pianos and guitars recorded with two microphones, and of chorus and reverb.

## What Changes

- Before the sides are added, each small patch of time and pitch is looked at by itself, and one side is turned where they work against each other.
- A song with an instrument that is wide as a whole, such as a synthesizer made of two opposite sides, stays as it was: made strong, it would drown the rest.

## Impact

- New `app/both_sides.py`; `app/note_model.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v22`); capability `transcription`. Drums and chords listen as before. Older scores stay as they are until drafted again.
