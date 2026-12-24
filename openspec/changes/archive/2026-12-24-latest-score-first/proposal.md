## Why

The start page introduces PopEx on every visit. A musician who comes back to a song scrolls past the welcome, a demo and the form for adding a recording: about 1,000 pixels on a laptop and three screens on a phone, where the links at the top of the page are hidden as well. The card of a recording also says "8 chord symbols" for a score that shows more than twenty, because only chords that last a whole bar were counted.

## What Changes

- Once a score exists, the top of the page names it, with its key, tempo, time and length, and opens it or its review.
- With recordings but no score yet, the welcome links to them.
- On narrow screens the links of the page stay, in a row under the name.
- The comparison of versions counts every chord shown. The card of a recording no longer gives a number of chords.

## Impact

- `app/static/app.js`, `app/static/styles.css`, `app/templates/index.html`, `app/library.py`; capability `song-library`. No stored data changes.
