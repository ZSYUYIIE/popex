## Decisions

- The line is added to the finished file, by where notes stand on their staff. That covers clefs that sound an octave lower, and parts written for a transposing instrument.
- It starts and ends at notes above the second ledger line, so that it does not begin on a note that is easy to read. Notes between them may go down to the middle of the staff, so that one line serves a whole run.
- No line where a bar of a staff has two voices: they follow each other in the file, and programs would apply the line to both.
- When the page shows only some bars, it closes the line at the last of them and begins it again at the first, in `keepBars`. Without its end the renderer drew the line but left the notes an octave too high.
- No line in a part written for a chosen instrument: wind players read high ledger lines, and the line was already moved to an octave that the instrument plays well.
- No 8vb for low notes: bass parts already use a clef that sounds an octave lower.

## Measured

In 150 random songs with all signs mixed, 56 lines were written and every one ends where it should; all files pass the MusicXML schema. The bundled renderer draws the line and the notes an octave lower.
