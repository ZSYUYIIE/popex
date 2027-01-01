# Design

## Decisions
- One line for each bar instead of a dynamics menu and a text field: a musician types "mf cresc." the way it is printed.
- The mark is under every part because a dynamic under the first part alone would hold for that part only.
- The words are a correction on a bar, so they follow the bar's moment in the recording as section names do.
- The words are slanted in the file. The bundled renderer joins two texts at one spot, and a chord such as C7#9 is text there, so the page gives the slanted words a line of their own.
- MIDI and the sound of the written notes do not change.

## Measured
- Every dynamic and a line with both pass the MusicXML 3.1 schema.
- Checked in a browser at 1366 and 390 pixels, beside a chord that is written as text, a section mark and the tempo.
