## Why

The notation page shows, plays and prints 128 bars at most. A song of four and a half minutes at 130 beats a minute has 146, so it opens without its end, and printing it takes two rounds with bar numbers typed in between. The limit dates from when drawing was slow: 162 bars open in 2.3 seconds, 128 in 2.0.

## What Changes

- The page shows, plays and prints up to 400 bars at once, thirteen minutes at 120 beats a minute in 4/4. Longer scores still open with a first range.

## Impact

- `app/static/score-notation.js`, `app/static/score-notation-audio.js`, `app/templates/score-notation.html`; capability `score-export`. The limits on size (8 MiB, 20,000 notes) stay.
