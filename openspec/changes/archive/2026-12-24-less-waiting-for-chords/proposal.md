## Why

Listening for chords was the longest step of a draft: 32 of 110 seconds for a recording of 8:30. Half of it was two median filters on one processor core, and a third was reading the recording and working out the same onset curve again for every tempo that is tried.

## What Changes

- The median filters run on all cores. Their rows and columns do not depend on each other, so the result is the same to the last bit.
- The onset curve is worked out once and tried at every tempo, also when a musician sets one.

## Impact

- Affected code: `app/audio_chords.py`, `app/analysis.py`, `app/chosen_tempo.py`
- No result changes, so no version does.
