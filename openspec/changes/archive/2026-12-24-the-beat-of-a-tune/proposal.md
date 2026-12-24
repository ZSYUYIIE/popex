## Why

Since a tune alone is written as one line, its bars are its weakest part: 32 of 100 are right, and of 24 tunes only 2 have the right beat all through. A beat tracker needs attacks that come back evenly, which a voice or a violin alone does not give. But the notes are known well by then, and where they start says much about the beat.

## What Changes

- The beat of a tune alone without drums is found from its notes, with a table of how common each place in the beat is with each length. The tempo may drift.
- The tempo a musician sets decides it, as before; 6/8 and 12/8, once chosen, still follow the sound.
- The review says in one sentence where beat and bars come from, instead of naming a harmony and an accompaniment that are not there. Silence or room noise around the music is no longer called an audience.

## Impact

- New `app/tune_beats.py`, `app/models/tune-beats-v1.json` and `scripts/train_tune_beats.py`; `app/score_api.py`, `app/score_pipeline.py` (`score-pipeline-v50`), `app/chosen_tempo.py`, `app/applause.py`; capability `score-drafting`. Other recordings are not affected. Older scores stay as they are until drafted again.
