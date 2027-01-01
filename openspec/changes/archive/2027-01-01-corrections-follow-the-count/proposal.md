## Why
A musician writes missing notes or drums, then moves the bar lines or doubles the tempo and drafts again. All that was written was then listed as not applied, or applied at the wrong moment, because only the start of its bar was remembered.

## What Changes
- The description of a correction also holds the end of its bar, the length of its beats and their number (correction log schema 4).
- Notes, drum hits and written bars are placed again through the recording when the song is counted differently.
- What has no place in the new count is still listed as not applied.

## Impact
- `app/recorded_places.py` (new), `app/score_corrections.py`, the start of `app/main.py`.
- Saved logs of schema 1 to 3 are read as before and learn the beats of their bars where these still fit.
- Issue #1001. Chords, keys and section names follow in another change.
