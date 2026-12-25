## Why

"Compare versions" is there to see two versions beside each other. On a phone of 390 px the column that says what is compared takes 235 of 320 px, and the second version is out of sight.

When only one version is drafted, "Chords only in this version" lists all its chords, though nothing was compared. The table also speaks of a "Measure" that is no bar, of chords "placed" and of "fingered" notes, and repeats the arrangement when it is the same for all.

With two recordings on the page, four regions of their cards have the same name.

## What Changes

- On a narrow screen what is compared stands above the versions, and two versions fit from 320 px on. It stays a table for screen readers.
- Chords are called special to a version only when another version has a draft.
- Everyday words. The arrangement is shown only when the versions differ in it.
- The setup command, the saved files, the piano roll and the bar by bar table are named with their recording.

## Impact

- Specs: `song-library`, `score-review`
- Code: `app/library.py`, `app/static/app.js`, `app/static/styles.css`
