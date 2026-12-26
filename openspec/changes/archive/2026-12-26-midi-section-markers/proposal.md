# Section markers in the MIDI file

## Why

The MusicXML shows where every section starts, with its letter or the name the musician gave it. The MIDI file of the same score says nothing about sections (`score_to_midi_bytes` never reads `sections`). In a DAW the musician sees bars 1 to 90 without a sign of the chorus, and has to place the markers by hand.

## What changes

- Every section start becomes a marker in the MIDI file, with the same text as the rehearsal mark in the MusicXML.
- Names the musician gave are used in the corrected file. The original prediction keeps the letters.
