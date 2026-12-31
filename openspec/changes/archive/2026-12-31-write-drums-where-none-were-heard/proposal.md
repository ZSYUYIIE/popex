## Why

A score in which no drums were heard cannot get any (#870). On main at 95119f3 `add_hit` is refused with "This score has no drum part to add hits to.", the piano roll has no lane to press and the table offers no hit to add. A drummer far behind the band (#590) is left out of the score for good, although the README promises drum notation and a draft that can be corrected.

The lane is also missing in bars without a hit when none of the shown bars has one, so a missing fill cannot be pressed there.

## What Changes

- A drum hit can be added to every score that can hold drums, also when none was heard and after the last one was deleted. The added hits make a drum part in the notation, MIDI, MusicXML and the written notes that are played.
- The piano roll shows an empty drum lane where hits can be added, and says what it is for in a score without drums.
- The keyboard writes drums too: `D` proposes a hit in a score without one, and `N` proposes the next hit after a chosen one.
- The page says that the drum part was written by the musician.

## Capabilities

### Modified Capabilities

- `score-review`: drum hits can be added to a score without a drum part.

## Impact

`app/score_corrections.py`, `app/static/app.js`, `app/static/styles.css`, tests, docs, README. The saved prediction, stored operations and score schema stay as they are. An older PopEx reports such an addition as not applicable and keeps it.
