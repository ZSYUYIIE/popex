# Change: Write playing techniques in the tablature

## Why
Sheets for guitar and bass say how a note is played: tapped, bent, hammered on, palm muted. In modern guitar music that is half of what there is to practise. PopEx could neither hear nor take any of it, so a corrected TAB still held only strings and frets.

## What Changes
- A note of a guitar or bass part takes a way of playing and a join to the next note of its string, written by the musician.
- Several chosen notes take one at one press, and copied bars carry them.
- The MusicXML file holds them as techniques, and the sheet draws them.

## Impact
- Affected specs: tablature, score-export
- Affected code: app/playing_techniques.py, app/score_corrections.py, app/score_construction.py, app/score_artifacts.py, app/static/app.js, app/static/score-notation.js
