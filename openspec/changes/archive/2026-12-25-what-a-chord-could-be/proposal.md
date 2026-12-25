## Why

About one chord symbol in fourteen is wrong, and nothing on the page says which. PopEx knows more than it tells: how likely each chord is, and what else it could be. Measured on 60 songs, the least likely tenth of the chords holds 62% of the wrong ones, and in 82% of those cases the right chord is among the next three.

The confidence shown until now is that of the root alone, so the commonest mistake, major for minor, did not lower it.

## What Changes

- A chord that may be wrong is doubtful: it has a question mark in the piano roll and in the table it is named so.
- "Check the doubtful chords" leads from one to the next. Each offers up to three other chords, one press each, and "It is right".
- With the keyboard: Shift+Q for the next one, 1 to 3 for the offered chords, Enter for "It is right".
- That a bar is right is a correction (`confirm_chords`) that changes nothing but the mark and can be undone.
- The confidence kept with a chord is that of the whole chord, its third included.

## Impact

- Affected specs: chord-symbols
- Affected code: `app/audio_chords.py`, `app/doubtful_chords.py`, `app/score_pipeline.py`, `app/score_artifacts.py`, `app/score_corrections.py`, `app/spelling.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`
- Score document schema 27 (`others` of a harmony entry); older scores stay readable and are flagged `doubtful-chords`.
