## Why

The score says when beat 1 could not be confirmed, but the musician can do nothing about it. On 16 well-known pop songs, one is still drafted with every bar starting on beat 3. Every note and chord then sits in the wrong half of its bar, and neither the tempo nor the time signature choice can repair that.

## What Changes

- Beside the draft score, **Bar lines** moves every bar line one or more beats later.
- The choice is saved as a moment in the recording, so it stays right when the tempo, the time signature or the beat grid changes. Drafting again applies it and hears the chords on the new bars.
- Where the beat could not be followed, the app says that setting the tempo helps.
- Score schema 20 records the musician as the source of the bar start and the bar line in `sources.barLine`.

## Impact

`app/beat_grid.py`, `app/score_api.py`, `app/score_sources.py`, `app/score_artifacts.py`, `app/audio_chords_pipeline.py`, `app/score_pipeline.py`, `app/db.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/beat-grid.md`. New endpoint `/api/jobs/{id}/score/bar-lines`, new column `score_bar_line_request`. Capability: `score-drafting`.
