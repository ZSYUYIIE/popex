## Why

The product definition asks for inversions and slash chords. PopEx never writes one: C over a bass on E is written `C`, and whoever plays from the symbols plays the wrong bass. In 909 annotated pop songs 7% of the chord time has a bass that is not the root.

## What Changes

- A chord symbol names its bass where the bass line written in the bar starts on the third, the fifth or a seventh of the chord and stays there: `C/E`, `Am/G`.
- Export, transposed parts, capo shapes and corrections already take such symbols.

## Impact

- New `app/slash_chords.py`; `app/score_pipeline.py` (`score-pipeline-v49`), `app/main.py`, `app/static/app.js`; capability `chord-symbols`. Older scores with chord symbols are flagged `slash-chords`.
