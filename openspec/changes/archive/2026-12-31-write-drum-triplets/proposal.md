## Why

Notes can be corrected in triplets, drum hits cannot (#886). A fill in triplets cannot be written at all, although fills belong to the drum part of the score package.

## What Changes

- A drum hit can be added, moved and copied on the thirds and sixths of a beat, with the same steps as notes.
- The drum part writes eighth, sixteenth and quarter-note triplets with their brackets, hands and foot apart.
- PopEx still writes the drums it hears on eighths or sixteenths.

## Capabilities

### Modified Capabilities

- `score-review`: drum hits can be written in triplets.

## Impact

`app/score_corrections.py`, `app/score_artifacts.py`, `app/score_construction.py`, `app/static/app.js`, tests, docs, README. Saved predictions do not change. An older PopEx cannot read a correction log with such a hit.
