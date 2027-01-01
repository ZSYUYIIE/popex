# Change: Write words and dynamics at a bar

## Why
A sheet for practice says more than notes: how loud, where it slows down, what to do there. PopEx had section names and chords but no place for such words, so they had to be added in another program after every export.

## What Changes
- While editing, the musician writes one line of words at the start of any bar.
- A dynamic at the start of the line is written as a dynamic under every part; the words stand once, above the first part.
- The sheet, the bar table and the MusicXML file show them.

## Impact
- Affected specs: score-review
- Affected code: app/bar_words.py, app/score_corrections.py, app/score_construction.py, app/score_artifacts.py, app/static/app.js, app/static/score-notation.js
