# Design

## Decisions
- The same correction as the playing techniques, with one more way to go on to the next note, so copying, moving and undo work as before.
- Each note says that it goes on, and the export joins them to one slur. A slur as an object of its own would have to be mended whenever a note under it moves.
- A slur over chosen notes ends at the last of them, because that is what marking a phrase means. It does not go on to the note after it.
- Fretted notes take no slur: a hammer-on, a pull-off or a slide says more.
- A slur whose first or last moment is not written in the part is left out of the file, so that no file has half a slur.

## Measured
- A melody with one, several and no slurs, over a bar line, from and to tied notes, and with chords: every start has its end. The file passes the MusicXML 3.1 schema.
- Checked in a browser at 1366 and 390 pixels.
