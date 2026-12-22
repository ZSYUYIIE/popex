## Why

Found while checking the bass TAB in the notation view on main. The synthetic test song's bass line, which is a single line, showed doubled noteheads, and 5 of its 50 notes had no tablature position. Each case is one held note that the note model heard as two pieces of the same pitch: G1 from 1.683 to 1.823 s, then G1 again from 1.834 to 2.323 s. Both pieces quantize to the same written beat. One line cannot sound one pitch twice at once, so the draft writes a unison pair that no player reads. The second piece also cannot get its own string, which makes it "unplayable" on bass.

## What Changes

- When building a draft, two notes on the same line with the same pitch and the same written start become one written note. The more confident piece is kept and lengthened to the later written end; the other piece's ID leaves the score. A review warning counts them.
- Repeated notes on different written beats, and the same pitch on different lines, are unchanged. MIDI still keeps unisons from different lines on separate channels.
- Raw events are unchanged.
- Score pipeline `score-pipeline-v24` (builder `score-construction-v7`). Scores with notes from v23 or earlier are flagged `joined-notes` with "Draft it again" guidance; they stay readable and downloadable.

## Capabilities

### Modified Capabilities

- `score-drafting`: adds the requirement "One written note per sounded note on a line".

## Impact

`app/score_construction.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`; tests that pin the pipeline version.
