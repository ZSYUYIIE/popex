## Why

About a third of the 4/4 songs in POP909 have a bar of two beats somewhere, mostly before a chorus. Counted in fours, every bar after it is half a bar off, with chords on beat 3 and the backbeat on 1. PopEx looks for such bars with the notes alone, by a model that learned from art songs without drums. In 14 passages with one inside it finds 4 of 20 at the right place, and 78% of the bar lines are right. A bar with one beat less or more is never found.

## What Changes

- A model that learned from pop songs with annotated bar lines also hears the drums and the bass around every beat.
- With drums, bars of three beats and a single extra beat are looked for as well as bars of two.
- The likeliest path through the beats also says which beat starts the bars of a song with drums.

## Impact

- New `app/drummed_bars.py`, `app/models/drummed-bars-v1.json`, `scripts/train_drummed_bars.py`; `app/half_bars.py`, `app/beat_grid.py`, `app/score_api.py`; `beat-grid-v20`; capability `score-drafting`. Songs without drums, the musician's own bar lines and marked bars stay as they are.
