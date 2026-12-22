## Why

Corrections point at notes and drum hits by event number, and at bars by bar number. Those numbers only count the events of one transcription and the bars of one grid. When a recording is transcribed again (stems were added, or a newer detector is used), the same number can belong to another note or hit, and a moved bar line gives the same number to another bar. On main `ba38421` the correction is then applied to that other note, hit or bar without a word: a deleted cymbal comes back and a different hit disappears.

The specification already promises that corrections whose target disappeared are reported, and `app/score_corrections.py` says they are never redirected. Neither holds after a new transcription.

## What Changes

- Every stored correction also keeps what its target was in the prediction it was made on: line, pitch and time of a note, kind and time of a drum hit, start of a bar.
- When the score is drafted again, each correction finds its target by that description, takes the new number, and is listed as not applied when nothing fits.
- Corrections saved by earlier versions get their description once at startup, from the score they were made on, before anything is drafted again.
- The correction log moves to schema 2. Schema 1 logs stay readable.

## Impact

`app/score_corrections.py`, `app/main.py`, `app/db.py`, tests, documentation. No change to predictions, saved scores, or the correction requests the page sends.
