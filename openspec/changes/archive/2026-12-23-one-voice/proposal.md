## Why

A draft can ask a singer for two notes at once. In 32 well-known songs drafted from stems, 42 places of the vocal line and 24 of the bass hold a chord. In 44 of the 48 pairs of which only one note was really played, the other is a sound just before it, mostly a slide or a touch of about a tenth of a second. The bass tablature then shows two strings for one note.

## What Changes

- The vocal and bass lines, from stems or from a full mix, are written one note at a time.
- A slide into a note is left out; two real notes on one place move apart where the grid has room; otherwise the longer one stays.
- The review notes say how many notes were left out. The transcription keeps them.

## Impact

- Specs: `score-drafting`.
- Code: new `app/one_voice.py`; `app/score_construction.py` (`score-construction-v11`), `app/score_pipeline.py` (`score-pipeline-v40`).
- Older scores stay as they are; drafting again applies it.
