## Why

On a recording, the review plays one bar at a time. To hear a phrase the musician presses Play, then Play again in the player, and from there the view is lost: the piano roll shows about ten bars at once on a computer and three on a phone and does not move, so the playhead leaves it, and after the last bar shown nothing in the table is marked any more. Hearing a hard bar again and again takes a click each time. The notation page can do all of this.

## What Changes

- "Play these bars" plays all the bars shown, and stops at their end.
- "Repeat" in the player plays the bar or the passage again until it is switched off.
- The piano roll moves on with the playhead, unless the musician has scrolled away.
- When the music plays past the bars shown, the next ones are shown, unless the musician has chosen other bars or is correcting something.

## Impact

- Specs: `score-review`.
- Code: `app/static/app.js`, `app/static/styles.css`.
