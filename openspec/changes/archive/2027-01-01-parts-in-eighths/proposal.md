## Why
A part in 7/8 or 5/8 inside a song in 4/4 was written with two of its bars in one of 7/4 or 5/4 (issue #1049). Prog, metal and fusion do this often.

## What Changes
- Such a part gets bars of 7/8 or 5/8 where it repeats after each of them. Parts in 7/4 and 5/4 stay.

## Impact
- Affected specs: score-drafting
- Affected code: app/sections.py, app/score_api.py, app/beat_grid.py (`beat-grid-v69`, so chords are heard again on the new bars)
