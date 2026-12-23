## Why

"Open notation" is the main action of a finished score, but the page it opens shows a form (#335). The musician reads a 32-character identifier and a machine timestamp, fills in view, part and bars, and presses "Render notation" before any music appears. Playback controls are dead until then, and the page does not look like PopEx.

## What Changes

- The page opens with the music. Part, size, version and sections act at once.
- The title line says what the score is, in a musician's words.
- Playback stays at the bottom of the window while the page scrolls through the music.
- Printing, downloads, review notes and technical notes follow the music.
- The page uses the app's theme and fits a phone.

## Impact

- Specs: `score-export`.
- Code: `app/templates/score-notation.html`, `app/static/score-notation.css`, `app/static/score-notation.js`, `app/static/score-notation-audio.js`, `app/static/theme.js` (new), `app/main.py` (asset versions).
- No API, schema or export changes. The checks on what is shown (exact saved version, size limits, local only) are unchanged.
