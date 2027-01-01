# Mark bars that end in the middle of a beat

## Why

A song in 4/4 can drop a single eighth: one bar of 7/8 among the others. Only whole beats could be taken from a bar, so every bar line after such a bar was half a beat off, and with it the chords, notes and drum parts (issue #893).

## What Changes

- The lengths offered for a shorter bar include 1.5, 2.5, 3.5 and so on, shown with their time signature.
- Drafting again keeps the side called right and moves the other by half a beat, whether the beat tracking ran on steadily, followed the music at once or slid to the new place.
- MusicXML writes 3/8, 5/8 or 7/8 for that bar, MIDI plays no empty half, and the piano roll, the count and every correction respect the half beat.

Not included: finding such bars without being told.

## Impact

- Spec: score-drafting
- Code: `app/short_bars.py`, `app/beat_grid.py`, `app/score_construction.py`, `app/engraving.py`, `app/score_artifacts.py`, `app/score_corrections.py`, `app/score_pipeline.py`, `app/score_audio.py`, `app/score_sources.py`, `app/main.py`, `app/static/app.js`
- A score with such a bar cannot be read by an older PopEx. Other scores are unchanged.
