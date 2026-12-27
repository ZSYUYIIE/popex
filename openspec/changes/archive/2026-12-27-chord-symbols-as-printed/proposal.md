# Chord symbols look like printed music

## Why

The notation page and its printed sheets write chords with letters and number signs: "Bb", "F#m7b5", "C7#9". Printed music, and notation programs that open our own file, write B♭, F♯m7♭5 and C7♯9. Beside notes a small b is easily read as a letter of the name. A sixth chord, "Bb6", is even drawn as "Bbmaj6", which nobody wrote.

## What Changes

- The page tells the renderer to use flat and sharp signs, and to write a sixth chord as 6.
- Chords that are plain words in the file, and the chord shapes for a capo, get the same signs.
- Files, the review and what a musician types stay as they are.

## Impact

- Specs: `score-export`
- Code: `app/static/score-notation.js`
