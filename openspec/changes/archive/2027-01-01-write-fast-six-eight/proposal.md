## Why
A presto in 6/8 without drums is written in 3/4 at two thirds of its speed or less (issue 986). Its dotted quarters are followed and its notes divide them in three, but eighths at more than 300 a minute cannot be followed by themselves.

## What Changes
- Where such eighths would be faster than 300 a minute, each followed beat is divided in three instead.
- The first third of the beat has to hold clearly more notes there, so that a fast shuffle stays in 4/4.
- Followed beats may be up to 375 a minute instead of 300.
- `beat-grid-v60`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/score_api.py`, `app/beats_in_threes.py`, `app/beat_grid.py`
- Songs with drums and slower 6/8 do not change.
