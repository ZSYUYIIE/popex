## Why
Above 120 beats a minute music in triplets stays in 4/4, and its triplets are mostly rounded to eighths and sixteenths (issue 1093).

## What Changes
- Music in triplets is written in 12/8 up to 145 beats a minute.
- Above 120 fewer notes on thirds are enough when the drums play triplets under a backbeat.
- `beat-grid-v79`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/beats_in_threes.py`, `app/steady_drums.py`, `app/score_api.py`, docs
