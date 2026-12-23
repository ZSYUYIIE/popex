## Why

Pop songs often put one bar of 2/4 into a song in 4/4, usually just before a chorus. About one in five songs in 4/4 in the POP909 collection has such an extra half bar in the middle, counting only songs whose published bar lines can be trusted (66 of 310). PopEx gives every bar the same number of beats, so from that bar to the end of the song every bar line, chord and drum pattern is half a bar off. The musician can move all bar lines, but then the part before the short bar is wrong instead (#312).

## What Changes

- A score can hold single bars with fewer beats than its time signature.
- Beside the draft score, under **How the song is counted**, the musician gives the number of a bar, how many beats it has, and on which side of it the bars are right. Drafting again shortens that bar, leaves the right side where it is, moves the other and hears the chords on the new bars. Marked bars are listed there and can be given all their beats back.
- MusicXML changes the time signature for that bar and back again, and MIDI plays no empty beats.
- Score schema 23 records a short bar's own length in the measure and the musician's marks in `sources.shortBars`.

Finding short bars by itself is a later change; this one gives it a score to write them in and a repair the musician controls.

## Impact

`app/short_bars.py` (new), `app/beat_grid.py`, `app/score_construction.py`, `app/engraving.py`, `app/score_pipeline.py`, `app/score_artifacts.py`, `app/score_corrections.py`, `app/score_sources.py`, `app/score_api.py`, `app/audio_chords.py`, `app/audio_chords_pipeline.py`, `app/db.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`, tests, `README.md`, `docs/beat-grid.md`. New endpoint `/api/jobs/{id}/score/short-bars`, new column `score_short_bars_request`. Capabilities: `score-drafting`, `score-export`.
