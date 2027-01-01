# Design

## Decisions
- Nothing is predicted. A technique is a correction on a note, kept in the log like all others and undone the same way.
- Two fields, since a tapped note is often pulled off into the next: how it is played, and how it goes on.
- One choice for hammer-on and pull-off. The frets decide which it is, also after a later change of pitch.
- A join needs another fret on the same string within two beats after the note ends, as drafted notes often end early.
- Techniques are added to the finished MusicXML notes, because long notes are split into tied ones several times on the way.
- MIDI stays as it is. How a bend or a palm mute sounds would be a guess.

## Measured
- All eight techniques validate against the MusicXML schema and are drawn by the bundled renderer, which labels every bend from the open string; the page corrects the number for the drawing only.
- Checked in a browser at 1366 and 390 pixels: choosing, saving, and the sheet, without sideways scrolling.
