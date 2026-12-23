## Why

A score has one key signature. When a song moves up for its last chorus, that chorus is written with accidentals on most of its notes and with chords and notes named for the wrong key (#357). In the published keys of POP909 146 of 909 songs move to another signature for at least 15 seconds. The guess of the key also suffers: made from both keys together, one song in B and C major was called "E Lydian, 2% sure" on its card.

## What Changes

- The score finds where a song stays in another key, changes the key signature there in MusicXML, MIDI and the notation, and names chords and notes for the key of their bar.
- The key is judged from the bars in the first key only, and each later part from its own bars.
- The card, the notation page and the review notes say where the key changes. When the home note is unclear they show the signature and its two usual keys instead of a guess.
- Score schema 24 adds `tonality.keyChanges`.

## Impact

`app/key_changes.py` (new), `app/tonal_context.py`, `app/spelling.py`, `app/engraving.py`, `app/score_construction.py`, `app/score_pipeline.py`, `app/score_artifacts.py`, `app/static/app.js`, `app/static/score-notation.js`, tests, `README.md`, `docs/engraving.md`. Capabilities: `score-drafting`, `score-export`, `score-review`.
