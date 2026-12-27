# A version reads the same everywhere

## Why

One recording is "62 BPM" on its card, in its notation and on paper, and "63 BPM" in the library and the comparison. Its tempo is 62.48. The library keeps it as 62.5 and rounds that again.

A version labelled "Live in Osaka" of the kind Live is listed as "Live in Osaka · Live", and one labelled "live" as "live · Live". A radio edit is "radio_edit" on the notation page.

"Compare versions (1)" opens a comparison of a single version with nothing.

## What Changes

- The tempo of a score is kept unrounded and rounded once, where it is shown. Tempos kept earlier that end in .5 are read again from their score at the start of the app, once per start.
- The kind of a version is left out where its label already says it.
- Versions can be compared from two on.

## Impact

- Specs: `song-library`
- Code: `app/score_pipeline.py`, `app/db.py`, `app/static/app.js`, `app/static/score-notation.js`
- No schema change.
