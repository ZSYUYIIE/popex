## Why

PopEx is measured by 40 songs of POP909, with the beats published for them. For 41 of the 909 songs these beats do not fit the notes: they may go at 138 a minute while the notes are played at 120. One of them, 220, is among the 40 and has been the worst for that reason.

## What Changes

- `scripts/measure_pop_songs.py` leaves out songs whose notes do not gather on parts of the published beats. Song 286 takes the place of 220.
- All four mixes are measured again, and `docs/what-to-expect.md` has the new numbers and says that the change of song raised them.
- The trees of Cycle 251 were trained again without such songs, to see whether these had done harm. They had not, so the model stays.

## Impact

- No behaviour of PopEx changes.
- Code: `scripts/measure_pop_songs.py`
