## Why
Some house music with claps was still written beside its kick (issue #1071).

## What Changes
- A kick a sixteenth beside the tracked beats is followed too.
- Claps decide where a bass makes the kick seem to be on both sides.
- Beats on a kick are not moved for hi-hats that seem to swing.

## Impact
- Affected specs: score-drafting
- Affected code: app/samba_kick.py, app/score_api.py, app/beat_grid.py (`beat-grid-v76`)
