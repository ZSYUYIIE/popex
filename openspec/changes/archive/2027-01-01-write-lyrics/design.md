# Design

## Decisions
- The text belongs to the bar and is shared out to the notes when the sheet is written. Notes are often corrected after the lyrics are typed; text tied to single notes would be lost with them.
- One field with `|` between bars, so that a verse is pasted once and not bar by bar.
- Syllables without a note stand at the last note of the bar. The musician sees that a note is missing, and no word is dropped.
- PopEx does not look up or recognise lyrics.

## Measured
- Words over a bar line, held syllables, too many syllables, grace notes and chords: the files pass the MusicXML 3.1 schema.
- Checked in a browser at 1366 and 390 pixels.
