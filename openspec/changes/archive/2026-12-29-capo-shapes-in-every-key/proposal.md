## Why

A guitarist with a capo reads chord shapes. PopEx writes them beside the chord symbols, but after a key change they are spelled for the old key: with a capo on fret 3, a last chorus in E after a song in Eb gets C#, G#, A#m and F# instead of Db, Ab, Bbm and Gb. The piano roll, where chords are corrected and doubtful ones settled, shows no shapes. Cadd9 or D7sus4, typed as a correction, get none at all.

## What Changes

- From each key change on, shapes are named for the new key, in the review, the piano roll and the notation.
- The piano roll shows the shape under each chord, and names it with the chosen chord and with the others that are offered for a doubtful one.
- A chord name with a clear root and the usual additions gets a shape, also when PopEx cannot write it as MusicXML harmony.

## Capabilities

### Modified Capabilities

- `chord-symbols`: shapes for a chosen capo follow the key and stand wherever chords are corrected.

## Impact

`app/chord_shapes.py`, `app/score_construction.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`, tests, docs. The saved score API gains `capoShapes.changes` where a key changes; nothing else changes shape, no score is out of date, and no dependency is added.
