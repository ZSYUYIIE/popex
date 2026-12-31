## Why

Corrections keep notes on quarter-beat steps (#876). PopEx writes the triplets it hears, but one that it wrote as an eighth and two sixteenths cannot be put right, and a heard triplet note that is moved or lengthened leaves its third for good. Triplets are part of the rhythm of the lead melody in the score package.

## What Changes

- Notes are added, moved and lengthened in quarter-beat steps or in thirds and sixths of a beat. The page has a choice of steps, also on the `T` key.
- Three chosen notes that follow each other within two beats become one even triplet with one press, or `Shift T`, and one undo takes it back.
- A triplet note keeps its third when its length changes, and can be moved to any line.
- Each line's `tripletBeats` stays what was heard. `writtenTripletBeats` counts the beats that the musician added.
- Triplets are even in a song that swings.
- A beat that is halfway from sixteenths to a triplet is written in twelfths, so every note in the MusicXML has a value.

## Capabilities

### Modified Capabilities

- `score-review`: triplets can be written when notes are corrected.

## Impact

`app/score_corrections.py`, `app/score_artifacts.py`, `app/score_construction.py`, `app/main.py` (`takesTriplets` in the saved score), `app/static/app.js`, tests, docs, README. Saved predictions do not change. An older PopEx refuses to read a correction log with thirds, so do not go back to it with such a log.
