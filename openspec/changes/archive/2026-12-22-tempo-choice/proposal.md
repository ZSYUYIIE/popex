## Why

In the graded test (20 songs, five levels), two songs are drafted at the wrong speed: a funk song at 134 beats per minute instead of 100, and a bebop song at 104 instead of 208. Every bar line, note position and chord after that is wrong. The musician can choose the time signature, but nothing lets them correct the tempo, so such a draft cannot be repaired.

## What Changes

- Beside the draft score, **Tempo** takes a number or the musician's taps along with the recording.
- Drafting again follows the beat in the recording at about that tempo and hears the chords on the new beats. The saved analysis stays as it was.
- The number means beats as the musician counts them, so dotted quarters in 6/8 and 12/8.
- When the snare falls between the followed beats, they move half a beat.
- The score records the choice in `sources.tempo` and says so among its warnings.

## Impact

`app/chosen_tempo.py`, `app/analysis.py`, `app/beat_grid.py`, `app/score_api.py`, `app/score_sources.py`, `app/score_artifacts.py`, `app/audio_chords_pipeline.py`, `app/db.py`, `app/main.py`, `app/static/`, tests, `README.md`, `docs/beat-grid.md`. New endpoint `/api/jobs/{id}/score/tempo`, new column `score_tempo_request`. Capability: `score-drafting`.
