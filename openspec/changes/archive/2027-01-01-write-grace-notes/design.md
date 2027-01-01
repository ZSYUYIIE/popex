# Design

## Decisions
- A grace note is one more way a note is played, so choosing, copying, moving and undo work as for the others.
- Only the notation changes. The saved score and the MIDI file keep the note, since it was played.
- The place of a grace note goes to the note before it. When the grace note stood on the simpler of the two places, it was played on the beat, and the note it leads to is written there.
- Grace notes are added after rests and beams are written, because they have no length, and before accidentals, because they can need one.

## Measured
- Before, on and together with the beat, over a bar line, several in a row, on a melody, an accompaniment and a TAB: the bars keep their length and the files pass the MusicXML 3.1 schema.
- Checked in a browser at 1366 and 390 pixels. The bundled renderer leaves out a slide that starts at a grace note on a TAB.
