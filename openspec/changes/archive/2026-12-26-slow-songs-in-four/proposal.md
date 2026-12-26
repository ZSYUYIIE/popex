## Why

Without drums, slow songs in four are often written in two, even where the beat is right: 29% of slow pop passages and 14% of slow art songs in 4/4. *Half as fast*, which PopEx now offers for a song that may be counted twice as fast, leads straight into it.

## What Changes

- For songs of 48 to 96 beats a minute without drums, the trees that tell quarters from eighths also say whether two or four beats make a bar. In doubt it is four.
- The review note says how to choose 4/4 where 2/4 is written, as it did the other way round.
- `beat-grid-v25`, `score-pipeline-v64`. Older drafts in 2/4 of recordings without drums are marked out of date (`note-metre`), unless the musician chose 2/4.

## Impact

- Capability: `score-drafting`
- Code: `app/pulse_level.py`, `app/bar_path.py`, `app/score_api.py`, `app/score_pipeline.py`
- Songs that really are in 2/4 are written in 4/4 more often than before. One press on 2/4 changes it.
