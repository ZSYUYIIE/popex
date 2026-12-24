## Why

Pressing Play in the notation starts the music at once. A musician who plays along, now also without their own part, needs both hands on the instrument and the tempo in mind before the first beat. The clicks over the recording (Cycle 122) sound during the song, not before it.

## What Changes

- *Count in* in the notation's player: one bar of clicks before the music starts, at its tempo and the chosen speed.
- The bar that comes is marked while it is counted, Stop ends the count, and a repeated passage is counted only the first time.
- A player set to the start of a bar is recognised as being in that bar.

## Impact

- Affected specs: score-review
- Affected code: `app/static/score-notation-audio.js`, `app/static/score-notation.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`
- No server change and no new dependency: the browser makes the clicks.
