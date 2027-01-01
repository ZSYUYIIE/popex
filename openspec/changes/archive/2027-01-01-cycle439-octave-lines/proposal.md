## Why

A guitar solo above the 15th fret, a synthesizer or a bass high on the neck was written with four to seven ledger lines. Nobody reads that at speed. Printed sheets write such passages an octave lower under an 8va line.

## What Changes

- A passage with at least three notes on the fourth ledger line or higher gets an 8va line on the sheet and in the MusicXML.
- Pitches, TAB numbers and the MIDI file stay as they are.

## Impact

- New `app/octave_lines.py`, called at the end of the MusicXML export. Saved scores are not changed, and older drafts get the line too.
- `app/static/score-notation.js` keeps the line when only some bars are shown.
