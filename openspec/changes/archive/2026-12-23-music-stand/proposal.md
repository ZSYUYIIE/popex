## Why

The score is made to be played from. With an instrument in the hands, the notation page still shows its title, choices and sections; Page Down cuts through the middle of a line of music; and the screen goes dark after a few minutes without a touch.

## What Changes

- "Full screen" leaves only the music and its player, on the whole screen where the browser allows it and in the whole window elsewhere.
- There, the arrow keys, Page Up and Page Down, and with them a page-turning pedal, turn whole lines of music.
- The screen stays on while the music is shown this way.
- When the music is laid out for another width, the bar at the top stays at the top.

## Impact

- Specs: `score-export` (added requirement).
- Code: `app/static/score-notation-stand.js` (new), `app/static/score-notation.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`, `app/main.py` (serves the new file). No API change, no dependency.
