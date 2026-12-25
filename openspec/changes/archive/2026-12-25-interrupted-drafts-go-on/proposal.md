## Why

A draft takes minutes, so PopEx is sometimes closed in the middle of one. Tried in the browser on main:

- Stopped while notes were detected, the recording says "Notes and drums need attention", as if something was wrong with it.
- Stopped while the beat and key were looked for, no draft button is left. The only way on is a retry among the technical steps.

## What Changes

- Such a recording says "Draft interrupted", explains that PopEx was stopped and that what was finished is saved, and offers "Go on drafting".
- Drafting runs a failed analysis again before the other steps, so one button always leads on.
- A step that failed for another reason keeps its own message.

## Impact

- Affected specs: score-drafting
- Affected code: `app/main.py`, `app/db.py` (one message), `app/static/app.js`
