## Why

Notes are corrected and added on the piano roll since Cycles 149 and 150. Drum hits and chords stand in the same roll and are still corrected only in the table, where one bar of drums has eight rows with a menu, a timing form and a delete button each.

## What Changes

- A press on a drum hit chooses it: change its drum, move it a quarter of a beat, delete it. A press on an empty place of the drum lane proposes a hit there, with the drum of that row.
- A press above the notes opens the chord of that bar for writing; Enter saves it.
- With the keyboard, D goes to the nearest drum hit and C to the chord of the bar.

## Impact

- Specs: `score-review` (added requirement).
- Code: `app/static/app.js`, `app/static/styles.css`. The corrections are the ones the table sends; no API change. The table keeps everything it had.
