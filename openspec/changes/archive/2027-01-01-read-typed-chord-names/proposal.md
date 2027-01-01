## Why
Chord names such as `C7#9`, `Gadd9` or `A7sus4` are ordinary in jazz, fusion and pop, but reached MusicXML as plain words, so other programs could not transpose or play them (issue #1008).

## What Changes
- Names with alterations, added notes, suspended sevenths, left out notes and `alt` are read and exported with their kind and degrees.
- The name stays printed as typed, in the files and on the sheet.
- A name that is not clear in full stays words.

## Impact
- Spec: chord-symbols.
- Code: new `app/chord_names.py`, `app/score_construction.py`, `app/version_keys.py`, `app/spelling.py`, `app/score_corrections.py`, `app/static/score-notation.js`.
- Drafted chords and saved scores do not change.
