## Why
Typing the tempo that a draft with drums already has often ruins its bars (issue 994). The sound is then followed anew by the plain tracker, without what the drum strokes say about the beat.

## What Changes
- A typed tempo at most 4% beside the one PopEx finds keeps the draft's beats and bars.
- At twice or half of that tempo the found beats are divided or joined, and the bars are looked for again.
- At any other tempo the sound is followed as before.
- `beat-grid-v64`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/score_api.py`
- Songs without drums, tapped beats and detected tempi do not change.
