# No empty staff in the score

## Why

A song whose notes are all in tablature, for example bass and drums, gets a staff above them that holds nothing but rests. It is called "Draft Pitched Events", a term of the program that the requirement "Parts have plain names" excludes. In a song of 87 bars it takes a quarter of every page. It was there because tempo and chord symbols need a place, but a tablature part has a staff for them.

## What Changes

- Tempo, chord symbols, section letters and capo shapes stand above the first staff of the first part that has notes.
- Drums alone with chord symbols get a staff called "Chords", so that nobody has to read chords off the drums. Without chord symbols they stand alone.
- Scores drafted before instrument parts existed have plain names for their one part.

## Impact

- Specs: `score-export`
- Code: `app/score_construction.py`, `app/main.py`
- Read when asked for: saved scores change without drafting again.
