## Why

The review of a score ends in five equal buttons. "Rebuild score" comes first and does not say how it differs from "Draft again" further up; the score data for programmers stands beside the files a musician wants, and the order differs from the one at the top of the card. After "Rebuild score" is pressed the button is gone and the keyboard focus is lost. And the note on separated stems still says that a full mix is split by register and names no sevenths, which has not been so for many versions.

## What Changes

- The review ends with Open notation, Download MusicXML and Download MIDI, in the order of the card's top.
- The score data, the draft without corrections and the rebuild are in one folded line, with a sentence on what a rebuild does.
- After a rebuild starts, the focus goes to the heading of the review, above its progress.
- The note on stems says what they are good for.

## Impact

- Affected specs: score-review
- Affected code: `app/static/app.js`, `app/static/styles.css`
