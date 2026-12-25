## Why

About a third of the notes of a real recording are doubtful: heard, but perhaps nobody played them. The piano roll shows them paler. The sheet music, which is what a musician reads, shows them like all others, so nobody can see there where to listen twice.

## What Changes

- The notation page draws doubtful notes with grey noteheads. A checkbox beside the caption says how many there are and turns the grey off; the browser remembers it.
- A note the musician changed or called right is black.
- Printed sheets and downloads stay black.

## Impact

- Specs: score-export
- Code: `app/score_construction.py`, `app/main.py`, `app/static/score-notation.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`
