## Why

The trees that look for shorter bars in songs with drums learned from made-up drummers who repeat a few bars evenly. Real ones vary their bars, play softly between the beats and grow their fills. Since soft hits are heard, such playing is sometimes taken for a new start: song 095 got a bar of two beats that is not there and lost 29% of its bar lines.

## What Changes

- Half of the drummers that the trees learn from play as people do, as for beat 1.
- The trees count more, the notes alone less, and a shorter bar costs more.

## Capabilities

### Modified Capabilities

- `score-drafting`: a free drummer is not taken for a half bar.

## Impact

`app/drummed_bars.py`, `app/half_bars.py`, the model file under a new name, `scripts/train_drummed_bars.py`, versions, tests, docs, `THIRD_PARTY_NOTICES.md` (new file name, same source). No new dependency. Existing drafts stay as they are and are marked out of date.
