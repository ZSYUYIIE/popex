## Why
Metal in triplets is mostly written at three quarters of its speed, or with its beats on another stroke of the triplet, so no bar line is right (issue 1091).

## What Changes
- Tracked beats that the hits divide in three stay when the snare has its backbeat on them.
- Where the tracked beats lie on another stroke of the triplet, they move to the one that the kicks and snares mark.
- The review note about a beat that slid speaks of a stroke, not of a sixteenth.
- `beat-grid-v78`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/steady_drums.py`, `app/score_api.py`, docs
