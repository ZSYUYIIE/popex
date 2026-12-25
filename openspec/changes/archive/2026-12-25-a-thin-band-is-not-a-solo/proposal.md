## Why

A recording in which hardly two notes sound together is written as one line, without accompaniment and chord symbols. In a dense, produced recording so little is heard that a whole band can look like that. Of 40 pop songs finished as in a studio (rooms, amplifiers, tone controls, compression) three were written as a single melody or bass, with no chords at all. Songs played plainly by a synthesizer never showed it, and those were all PopEx was measured on.

## What Changes

- The notes of one line reach over 30 semitones or less, or hardly meet at all. A recording whose notes reach wider and meet more is a band (`stem-notes-onset-v38`).
- An older draft with drums and notes but no chord symbols says that it may be such a band.
- Contributors can measure drafts on songs finished as in a studio: `scripts/measure_pop_songs.py --finished`. The users' guide says what comes out of those.

## Impact

- Specs: `transcription`
- Code: `app/single_line.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, `scripts/studio.py`, `scripts/measure_pop_songs.py`
