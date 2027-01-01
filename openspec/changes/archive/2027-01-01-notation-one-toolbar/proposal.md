## Why

On a laptop the sheet music page spent five rows above the first staff: the title with a sentence about the review, labelled choices, sections, and a caption that repeated them. Printing, full screen and the way to the corrections stood in three different places, and on a phone two of them only below the music. On a wide screen the player took two lines. The page read like a form, not like a music stand.

## What Changes

- Edit, Print or download, and Full screen stand together beside the title, at every width.
- The choices are one row without labels above them; each says what it is by its value, and keeps its name for screen readers and where there is no room for the row.
- Sections, the hint and the grey switch share one row.
- The player is one line from the edge to the edge of the window, without the second slider in seconds. Repeat, Count in and Follow are switches that look on or off.
- "Original prediction" is called "Without corrections", and messages about the recording say what still works in plain words.

## Impact

- Spec: interface.
- Code: `score-notation.html`, `score-notation.css`, `score-notation.js`, `score-notation-audio.js`.
- No change to files, printing, playback or data.
