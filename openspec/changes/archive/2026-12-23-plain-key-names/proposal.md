## Why

A song in C major is called "C Ionian (major)" on its card, above the notation, in the library and in the review notes. PopEx is for intermediate musicians, who say C major. The mode names help where they tell something apart, as in D Dorian or G Mixolydian; for the two everyday keys they only stand in the way.

## What Changes

- Major and natural minor are named "C major" and "A minor" everywhere. The other modes and scales keep their names, in lower case where they are words ("A harmonic minor", "G major pentatonic").
- Scores saved before show the same words without being drafted again.

## Impact

- Specs: `score-review`.
- Code: `app/tonal_context.py`, `app/main.py`, `app/static/app.js`, `app/static/score-notation.js`. The identifiers in the data (`ionian`, `aeolian`) stay.
