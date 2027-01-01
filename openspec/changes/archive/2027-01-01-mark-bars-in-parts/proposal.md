## Why
In a song whose parts have different time signatures, marking one shorter bar turned the whole song into one time signature, so every other part got wrong bar lines. Moving the bar lines repairs only one of the parts (issue #943).

## What Changes
- A shorter bar marked in such a song counts for its own part. The other parts keep their bars.
- Several parts can each be put right with a mark of their own.

## Impact
- Affected specs: score-drafting
- Affected code: app/sections.py, app/score_api.py, app/score_sources.py, app/stops.py, app/main.py
- The saved choice has a new optional field `inParts`. Choices saved before stay as they are.
