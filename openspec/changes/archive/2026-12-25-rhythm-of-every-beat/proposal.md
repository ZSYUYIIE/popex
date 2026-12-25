## Why

The rhythm of a draft comes from fixed limits: a note is a sixteenth or part of a triplet when it lies within 30 ms of its place. Songs made by a computer are played that exactly. People are not. On 115 real piano performances with known beats, only 79% of the notes that the printed music has are written on their place. For Schumann and Liszt it is 71% and 60%. Triplets become sixteenths, sixteenths become eighths, and in songs of the Lieder corpus played exactly, triplet accompaniments pass for swing.

## What Changes

- Every beat of every line is divided in one, two, four, three or six, whichever explains its notes best, given how exactly and how late the line is played, the beats around it, and the other lines and the drums.
- Triplets with a note on the first third, and dotted rhythms, no longer pass for swing.
- The hand-made rules for sixteenths, triplets and quick notes of pitched lines go. Drums keep theirs.
- Older drafts with notes are marked out of date with the reason `beat-rhythm`.

## Impact

- Specs: score-drafting
- Code: `app/beat_rhythm.py` (new), `app/score_construction.py` (`score-construction-v12`), `app/score_artifacts.py`, `app/score_pipeline.py` (`score-pipeline-v61`)
