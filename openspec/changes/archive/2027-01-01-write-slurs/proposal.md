# Change: Write slurs over notes of any part

## Why
A singer, a horn player or a pianist reads from slurs which notes belong to one breath. The musician could join fretted notes only.

## What Changes
- A note of a part without strings can be slurred to the next note of its line, one or several notes at a press.
- Notes slurred one after the other are under one slur, on the sheet and in the MusicXML file.

## Impact
- Affected specs: score-review
- Affected code: app/playing_techniques.py, app/score_construction.py, app/score_corrections.py, app/static/app.js
