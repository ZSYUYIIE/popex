## Why

A line is written on sixteenths only when they make up 15% of its notes. Most songs have fewer: a dotted eighth and sixteenth here and there. Those notes are rounded to the wrong eighth. On 16 famous pop songs with exact references, 3.7% of the correctly heard notes start in the wrong place for this reason. In art songs written at their own tempo it is 7.5% (Schubert's "Der Lindenbaum": 14%).

## What Changes

- A few sixteenths are enough when there are at least four, they are at least 2% of the line, and they stand out from the notes that fit neither grid.
- In a line on sixteenths, a note's end falls on an eighth unless another note of the line starts on that sixteenth, so the page stays calm.
- Each line records its stray onsets (score schema 22). `score-pipeline-v33`, `score-construction-v8`. Older scores with notes are flagged `few-sixteenths`.

## Impact

`app/score_construction.py`, `app/score_artifacts.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/rhythm-grids.md`. Capability: `score-drafting`. The drum part keeps its own rule.
