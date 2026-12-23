## Why

2/4 cannot be written (issue #312). Of 36 pieces with published sheet music, eight are in 2/4, such as "Die Forelle", "Gute Nacht" and the Turkish March. They are drafted in 4/4 with two of their bars in one. "Heidenröslein" even has every bar line in the middle of a bar, and the time signature choice offers nothing that repairs it. A song in 5/4 cannot be written either.

## What Changes

- The time signature choice also offers 2/4 and 5/4.
- A recording drafted in four without drums mentions 2/4 in its review notes.
- With 2/4 chosen, beats counted twice as fast are still halved, as in 4/4.

With 2/4 chosen, "Gute Nacht" and "Heidenröslein" have all their bar lines in place (51% and 0% of the sheet's before), and with 5/4 chosen the 5/4 test song does.

## Impact

`app/score_sources.py`, `app/score_api.py`, `app/metre_from_notes.py`, `app/db.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/beat-grid.md`. Capability: `score-drafting`. The score schema is unchanged. Neither time signature is detected automatically, because a bar of 2/4 sounds like half a bar of 4/4.
