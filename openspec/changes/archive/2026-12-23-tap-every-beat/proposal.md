## Why

Where a solo player speeds up, slows down and waits, no beat tracker keeps the count (#311). On 12 recorded piano performances with known bar lines (ASAP, used for testing only) 55% of the bar lines were right, and wrong bars make wrong rhythms. Setting a tempo or moving bar lines cannot help: there is no single tempo, and every slip shifts the bars after it. A musician can count such a performance without trouble.

## What Changes

- The musician can tap every beat while the recording plays, starting on beat 1 of a bar. Drafting again puts the bars, rhythms and chords on those beats.
- A tap is moved to the notes it was meant for, so a hand that is a little late or uneven does no harm.
- Tapping can be stopped, taken up again, done at half speed, and corrected by going back and tapping on from there.
- Review notes that report lost beats say that tapping helps.

## Impact

- Specs: `score-drafting`.
- Code: new `app/tapped_beats.py`; `app/score_api.py`, `app/beat_grid.py`, `app/score_sources.py`, `app/score_artifacts.py`, `app/audio_chords_pipeline.py`, `app/db.py` (new column `score_tapped_beats_request`), `app/main.py`, `app/static/app.js`, `app/static/styles.css`.
- API: `PUT /api/jobs/{id}/score/tapped-beats`; `tempoChoice` gains `tappedBeats`, `minimumTappedBeats` and `tappedBeatsUrl`.
- Scores without taps do not change.
