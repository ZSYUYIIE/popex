## Why

Ten well-known art songs and twelve piano pieces were played as audio, drafted in the app and compared with their published sheet music. Without drums, bars are often wrong: Schubert's "Der Lindenbaum", Brahms's "Wiegenlied" and Fauré's "Après un rêve" are in 3/4 but drafted in 4/4, with about a third of their bar lines in place, and most songs are written twice as fast as the sheet because the tracker counted eighths. The bar length then comes from the audio's loudness pattern, or from a 4/4 fallback.

The notes hold the answer: harmony, the lowest note and long notes start with the bar.

## What Changes

- With fewer than eight drum hits, the notes say whether a bar has three or four beats, with weights fitted on 1,032 public-domain songs (CC0) that leave the ten test songs out.
- The notes also say when the tracked pulse is the eighth note. Every other pulse is then dropped, now in 3/4 too, and the score names the tempo read first.
- The score records `meterSource: notes` and its chance, and a review note asks to check the bars.
- `beat-grid-v9`, `score-pipeline-v32`, score schema 21. Older scores without drums are flagged `note-metre`.

## Impact

`app/metre_from_notes.py` (new), `app/beat_grid.py`, `app/score_api.py`, `app/score_artifacts.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/beat-grid.md`, `THIRD_PARTY_NOTICES.md`. Capability: `score-drafting`. Recordings with drums are not affected.
