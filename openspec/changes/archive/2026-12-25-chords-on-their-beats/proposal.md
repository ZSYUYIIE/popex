## Why

PopEx writes two or more chords in a bar where it hears them, but a musician could only write one chord for a whole bar:

- Correcting one of two chords replaced both, so a bar with C and F could not be mended to C and Fm.
- Removing the chord of a bar with two of them said "Chord symbol removed" and changed nothing.

## What Changes

- A bar has one field for each beat, on the piano roll and in the table. A chord stands where it starts, and an empty beat keeps the chord before it.
- A new correction, `set_bar_chords`, holds the chords of a bar with their beats. `set_chord` stays and now replaces or removes all chords of the bar.
- A press on a chord in the roll goes to the field of its beat, and chord names that stand close together are narrowed so they do not run into each other.
- In 12/8 the table names the beat a chord starts on, where it said "halfway through the bar" for all of them.

## Impact

- Affected specs: score-review
- Affected code: `app/score_corrections.py`, `app/score_artifacts.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`
- Saved corrections stay as they are.
