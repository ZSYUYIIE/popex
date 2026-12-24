## Why

Live versions are recordings PopEx has to handle, and they start and end with applause. It was heard as cymbals and stray notes, and written: 16 pop arrangements with real applause around them got up to 46 bars more than the music has, with chord names in them. One of 21 bars became 67.

## What Changes

- The two ends of a recording are searched for an audience. What is heard there is left out of the notes and drum hits, so it gets no bars.
- The review says how many seconds were left out.

## Impact

- New `app/applause.py`; `app/transcription_pipeline.py` (`stem-notes-onset-v21`), `app/score_pipeline.py`; capability `transcription`. Older scores stay as they are until drafted again.
