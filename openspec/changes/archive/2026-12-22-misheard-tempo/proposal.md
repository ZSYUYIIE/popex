## Why

In the graded test (20 songs, five levels), a funk song at 100 beats per minute is followed at 134: syncopated sixteenths make the tracker count four beats where three are played. Only 11% of its bar lines and 2% of its notes are in the right place. The musician can now set the tempo, but has to notice the error first, although the drums already show it.

## What Changes

- A tracked tempo at which the snare never repeats, while many notes fall on thirds of a beat, counts as misheard.
- The beat is then followed again at related tempos, and the slowest one at which the snare has its backbeat and the thirds clear is used for bars and chords.
- The score says which tempo it left and which it follows. The musician's own tempo comes first, and the saved analysis is unchanged.
- The beat grid becomes `beat-grid-v6`, the score pipeline `score-pipeline-v28`.

## Impact

`app/beat_grid.py`, `app/chosen_tempo.py`, `app/score_api.py`, `app/audio_chords_pipeline.py`, `app/score_pipeline.py`, tests, `README.md`, `docs/beat-grid.md`. Capability: `score-drafting`.
