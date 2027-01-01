# Change: Write thirty-second notes by hand

## Why
Fast runs and drum fills often have eight notes to a beat. PopEx does not hear them, and the musician could not write them either: every correction on an eighth of a beat was refused.

## What Changes
- Notes and drum hits can be placed, moved, lengthened, typed and copied on eighths of a beat.
- "Thirty-seconds" joins the steps of the note editor.
- Corrections keep a sixteenth as a thirty-second when the song is counted at half the tempo, where they were shifted or lost before.

## Impact
- Affected specs: score-review
- Affected code: app/score_corrections.py, app/score_construction.py, app/score_artifacts.py, app/engraving.py, app/recorded_places.py, app/static/app.js
