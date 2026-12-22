## Why

The drum detector gives every onset one label from the balance of three bands in the whole mix. A hi-hat never outweighs a band, so hi-hats and cymbals are almost never written, and guitar strums are written as snares.

Measured on seven generated songs with exact references, F1 within 50 ms: kick 46, snare 42, hi-hats and cymbals 2. On eight songs without drums it writes 1,006 drum hits. Even drums alone give snare 35.

The drum part, the meter, beat 1, swing and the left-out drum sounds of the accompaniment all build on these hits.

## What Changes

- Each drum gets its own probability at each onset, from how nine bands jump and ring there, so a hi-hat is found together with a kick or snare.
- A full mix without a steady drum part gets no drum part, and the transcription says so.
- The model is a table of small decision trees made by a script in this repository from clips it composes. No recording, dataset or pretrained model is involved, and nothing is downloaded.
- `drum-voices-v1` and `stem-notes-onset-v4`. Drafting again hears the drums anew. Scores with drum hits from the earlier detector are flagged `drum-voices`.

## Impact

`app/drum_voices.py`, `app/models/drum-voices-v1.json`, `app/percussion_transcription.py`, `app/percussion_interpretation.py` (twice as many events allowed), `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, `scripts/train_drum_voices.py`, tests, documentation and notices. The raw event format does not change.
