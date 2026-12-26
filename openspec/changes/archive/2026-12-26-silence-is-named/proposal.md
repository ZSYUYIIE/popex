## Why

A recording without sound, as from a muted input or the wrong channel, ends in "Audio analysis did not finish, so no score was drafted. Draft the score to try it again." and a list of steps that wait. Trying again never helps, and the reason is only found under *Every step and its files*.

## What Changes

- The card says that PopEx hears no sound in the recording, and what to check.
- It offers no second draft and lists no waiting steps. The analysis alone can still be repeated under *Every step and its files*.
- Every other failed analysis keeps its second try.

## Impact

- Specs: `recording-intake`
- Code: `app/analysis.py`, `app/main.py`, `app/static/app.js`
