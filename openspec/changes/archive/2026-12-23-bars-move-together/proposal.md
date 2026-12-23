## Why

In music without drums, moving the bar lines does not hold. The search for bars takes the musician's bar line as one more sign and goes back to its own choice a bar or two later. In 99 art songs, 192 of 237 moves by one, two or three beats add bars that slip by a beat, and 32 change the length of the bars, so a song in 4/4 can turn into 3/4. A steady recording at 120 BPM ends up with bars of 1.3 to 1.7 seconds instead of 2.

## What Changes

- Moving the bar lines moves every bar by the same beats. The number of beats per bar, and the bars where the tracker lost a beat, stay as they were.
- Where the tracked beats lie in one even row, no beat was lost, so no bar slips.
- Older scores without drums whose bar lines were moved are marked out of date.

## Impact

- Specs: `score-drafting`.
- Code: `app/bar_path.py`, `app/beat_grid.py` (`beat-grid-v13`), `app/score_pipeline.py` (`score-pipeline-v43`, reason `moved-bars`).
- Bars found without the musician's help change only where the beat is perfectly even.
