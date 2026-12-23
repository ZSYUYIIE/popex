## Why

The bar table and the piano roll stop at bar 64. A pop song has 70 to 130 bars, so the last choruses can be neither heard bar by bar nor corrected in the app; it only advises to download MusicXML (#352). Before that point the table is one list of 64 bars with up to 24 notes each, and the piano roll above it squeezes all of them into one strip.

## What Changes

- One control chooses the bars to review: a section of the song, or sixteen bars when the sections do not cover it. "Earlier" and "Later" step through all of them.
- The piano roll now stands beside the table, and both show the chosen bars.
- A link opens the same bars in the notation.
- The choice stays through corrections, undo and page updates.

## Impact

`app/static/app.js`, `app/static/styles.css`, tests, `README.md`, `docs/one-action-draft.md`. No change to the API or to saved scores. Capability: `score-review`.
