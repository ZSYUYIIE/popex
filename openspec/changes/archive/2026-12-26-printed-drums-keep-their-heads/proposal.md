## Why

On a printed full score the hi-hat has round noteheads like the snare, though it has crosses on the screen and in the MusicXML file. Before printing, the grey of doubtful notes is taken away, and every special notehead went with it. So it has been since Cycle 223, whenever *Doubtful notes in grey* is on, which it is at first.

## What Changes

- Only the noteheads that carry a colour lose it. Crosses and triangles stay.

## Impact

- Specs: `score-export`
- Code: `app/static/score-notation.js`
