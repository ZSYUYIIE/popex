## Why

The key is the first thing a finished recording says, and its home note is often wrong: in 12 of 40 whole pop songs, and in 9 of 29 pieces with printed keys. Nine of the twelve follow one pattern: a song in C major that stays on its G chords is called G Mixolydian. The home note comes from how long each note and chord sounds. A listener goes by the order of the chords.

## What Changes

- The order of the chords and the resting notes of the melody say which of the seven notes of the key signature is home. The confidence is how often such a call is right.
- Eight bars that rest on another chord of the same key are no longer listed as another key.
- Older scores with chord symbols are marked out of date.

## Impact

- Specs: `score-drafting`.
- Code: new `app/home_note.py`, `scripts/fit_home_note.py`; `app/tonal_context.py` (`modal-collections-v6`), `app/score_pipeline.py` (`score-pipeline-v42`, reason `home-note`).
- The key signature itself is chosen as before.
