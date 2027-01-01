# Leave out drums that nobody plays in jazz

## Why
In 36 made-up jazz pieces without a bass drum every score has one, with 9 to 157 strokes, and 30 have a snare that nobody plays. They come from the plucked bass, the brushes and the piano. In these pieces about half of the written drum strokes are true.

## What Changes
- In a song that swings, a kick or a snare of which no stroke is heard surely is left out of the score.
- A review note says how many strokes were left out.
- `score-pipeline-v76`.

## Impact
- Specs: score-drafting
- Code: new `app/jazz_kit.py`, `app/score_pipeline.py`, `app/score_api.py`
