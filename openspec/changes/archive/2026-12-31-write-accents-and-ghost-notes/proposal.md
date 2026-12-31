## Why

A musician can correct which drum was hit and when, but not how it was struck (#881). A groove is read and played by its accents and ghost notes, and the score package names accents.

## What Changes

- A chosen drum hit can be marked as an accent or a ghost note, or plain again, with buttons and the keys A and G.
- The notation, its print, the MusicXML, the MIDI file and the written notes follow.
- Copying a groove takes the strokes along.
- PopEx claims neither by itself, and the measured strength of a hit stays as it was.

## Capabilities

### Modified Capabilities

- `score-review`: the stroke of a drum hit can be written.

## Impact

`app/score_corrections.py`, `app/score_artifacts.py`, `app/score_construction.py`, `app/score_audio.py`, `app/static/app.js`, `app/static/score-notation.js`, `app/static/styles.css`, tests, docs, README. Saved predictions do not change. An older PopEx cannot read a correction log with a stroke.
