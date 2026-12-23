## Why

PopEx writes flats only when the key signature has flats (#338). In C, G, D, A and E major and their minors, the most common borrowed chords come out as A#, D# and G# where every musician writes B flat, E flat and A flat, and the notes under them are spelled the same odd way. Accidentals are also repeated on every note of a bar, and a note that returns to the plain pitch gets no natural sign, so it is read wrong.

## What Changes

- Chords and notes are named from the key, the sounding chord and the circle of fifths, in the notation, the exports, the review and the comparison.
- A chord the musician typed keeps its spelling. Pitches and MIDI do not change.
- Each accidental is written once a bar, with a natural where a line returns, and none on a note tied over the bar line.
- Saved scores read better at once, without drafting again.

## Impact

- Specs: `score-export`.
- Code: `app/spelling.py` (new), `app/engraving.py`, `app/score_construction.py`, `app/main.py`.
- No schema or stored data changes.
