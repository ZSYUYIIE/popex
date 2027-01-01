# Follow the tempo of the hits

## Why

Busy sixteenths make the beat tracker follow a tempo that nobody plays, so every bar is wrong (issue #905): in 13 of 24 made-up fusion, metal and fast guitar pieces, and in 1 of 37 pop songs.

## What Changes

- Where the tracked beats fit none of the drum hits, the tempo on whose sixteenths the hits stand most sharply is followed, also when it moves a little.
- A review note names both tempos.

## Impact

- Spec: score-drafting
- Code: `app/steady_drums.py`, `app/score_api.py`, `app/beat_grid.py` (`beat-grid-v37`)
- Songs whose tracked beats fit the hits keep their bars.
