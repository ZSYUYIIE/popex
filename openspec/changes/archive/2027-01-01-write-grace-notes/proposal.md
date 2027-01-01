# Change: Write grace notes

## Why
A quick note before the one that is meant was written with a length of its own, and made a simple rhythm hard to read.

## What Changes
- Any note that leads to a plain note of its line can be marked as a grace note, one or several at a press.
- The sheet and the MusicXML file write it small before that note, on the staff and on the TAB, and simplify the rhythm around it.

## Impact
- Affected specs: score-review
- Affected code: app/grace_notes.py, app/playing_techniques.py, app/score_construction.py, app/score_corrections.py, app/static/app.js
