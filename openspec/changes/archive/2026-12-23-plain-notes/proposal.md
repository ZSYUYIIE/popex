## Why

Every score carries about 13 review notes. Nine of them are the same for every song, so the few that are about this song drown in them, and most use the words of the pipeline: "quantization", "harmonic window(s)", "editable-interpretation part label" (#347). The page also cut the list at twelve notes and each note at 240 characters.

## What Changes

- The notes are written in a musician's words, with proper singular and plural.
- What is true of every draft is listed apart from what is about this song, in the app and on the notation page.
- No note is cut off. One line about internal part labels is gone; its numbers stay in the score data.

## Impact

- Specs: `score-review`.
- Code: `app/review_notes.py` (new), the texts in `app/score_construction.py`, `app/score_pipeline.py` and `app/score_api.py`, `app/main.py`, `app/static/app.js`, `app/static/score-notation.js`.
- API: the saved score gains `everyDraftNotes`. Notes of scores drafted earlier keep their old words but are sorted the same way.
