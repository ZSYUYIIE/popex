## Why
In a slow song without drums the bars are often wrong even when the musician types the real tempo, chooses the time signature and sets a bar line (issue 992). Whole beats are followed then, and syncopated notes lead the tracker between them.

## What Changes
- Up to 110 beats a minute, half beats are followed at a typed tempo, and the bars say which of them are beats.
- The time signature is still counted in whole beats.
- `beat-grid-v63`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/score_api.py`, `app/bar_path.py`
- Songs with drums, detected tempi, 6/8 and 12/8 do not change.
