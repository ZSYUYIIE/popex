## Why

The song library and the version comparison show the first tempo estimate of the audio analysis, not the tempo the score is written in (#328). The two differ whenever the beat grid refined the tempo, dropped every other beat, followed the drums or the musician's choice: the library can show a tempo twice as fast as the score. And when a musician chooses a tempo that does not fit the recording, the score says it was followed, although the bars follow another tempo.

## What Changes

- Every saved score records its tempo, in the beats a musician counts. Scores saved earlier are filled in when the app starts.
- The library and the comparison show it. Without a score they show the estimate as "about".
- A chosen tempo is only called followed when it was; otherwise the review note names the tempo the bars follow and suggests tapping.

## Impact

- Specs: `song-library`, `score-drafting`.
- Code: `app/db.py` (new column `score_tempo_bpm`), `app/score_pipeline.py`, `app/score_api.py`, `app/library.py`, `app/main.py`, `app/static/app.js`.
- API: `GET /api/library` and the comparison gain `tempoSource`.
