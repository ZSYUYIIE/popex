## Why

Drums are always written on eighths. Since hi-hats are heard, a sixteenth-note groove loses strokes: in a generated funk song 161 of 487 drum hits share an eighth with another hit of the same voice and are not written, and 200 are moved by more than 50 ms. Pitched lines have earned sixteenths from their onsets since Cycle 37.

## What Changes

- The drum part is written on sixteenths when its hits show them, by the evidence a pitched line needs; otherwise on eighths. Swung songs keep eighths.
- Corrections can place drum hits on sixteenths.
- The saved score records the drum grid (`percussion.gridUnit`, schema 19). `score-pipeline-v26`; older scores with drums are flagged `drum-sixteenths`.
- A drum hit is never written twice where its length crosses a beat.

## Impact

`app/score_construction.py`, `app/score_pipeline.py`, `app/score_artifacts.py`, `app/score_corrections.py`, `app/engraving.py`, `app/main.py`, `app/static/app.js`, tests, documentation.
