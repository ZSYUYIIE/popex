## Why

PopEx finds the bars of a pop song with a plain beat (kick on 1 and 3, snare on 2 and 4) but not with the grooves drummers really play. In 29 famous pop songs with syncopated kicks, sixteenth hi-hats, snares on 3 or off the beat, and fills, 54% of the bar lines are right, against 93% with a plain beat. Eleven of the songs are counted twice as fast. The beat tracker had found the right pulse in nearly all of them; the rules that pick the beat and beat 1 from it only know the plain beat.

## What Changes

- In 4/4 with drums, the whole song is laid over one bar for each of the twelve ways to count it, and small decision trees weigh what falls on every sixteenth: kicks, snares, other drums, bass, notes, harmony. This decides together whether the tracker counted beats or eighths, and where bars start.
- What the musician sets stays above it. Bars of two beats are still looked for.
- Older scores in 4/4 with drums are marked out of date.

## Impact

- Specs: `score-drafting`.
- Code: new `app/groove_bars.py`, `app/models/groove-bars-v1.json` (28 KB), `scripts/train_groove_bars.py`; `app/score_api.py`, `app/beat_grid.py` (`beat-grid-v14`), `app/score_pipeline.py` (`score-pipeline-v44`, reason `groove-bars`).
- Three beats per bar, 6/8 and music without drums are found as before.
