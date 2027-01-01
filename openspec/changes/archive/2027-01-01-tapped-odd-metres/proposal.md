## Why
Songs with drums in 5/4 and 7/4 are heard as such, but not once the musician taps their beats (issue 998). They are written in 4/4 or 3/4 then.

## What Changes
- With an automatic time signature, bars of five and seven are looked for on tapped beats too.
- `beat-grid-v66`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/score_api.py`
