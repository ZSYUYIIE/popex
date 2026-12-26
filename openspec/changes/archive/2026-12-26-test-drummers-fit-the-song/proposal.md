## Why

`scripts/measure_pop_songs.py` gives every song a made-up drummer. In 4 of the 40 songs it plays a shuffle, in thirds of the beat, under music that divides the beat in two and four. No band plays like that, and such a mix has no right answer: the drums say 6/8 and the rest 4/4. Four of the five drafts with a wrong tempo were of two of these songs, so the published numbers and #591 blamed PopEx for a fault of the test.

## What Changes

- A song whose notes are not in thirds never gets a drum pattern in thirds. The other 36 songs are played exactly as before.
- All three mixes are measured again, and `docs/what-to-expect.md` has the new numbers, the lower ones included, and says what changed.

## Impact

- No behaviour of PopEx changes.
- Code: `scripts/measure_pop_songs.py`
