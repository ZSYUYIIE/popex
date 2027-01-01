# Note timing corrections

## On the piano roll

The quickest way to correct a note is the piano roll above the bars. Press a note, or give the roll the keyboard and walk through the notes with the left and right arrows. Under the roll stand the name, place, length and line of the note, and what can be done with it. On a phone held upright both stay at the lower edge of the screen while the roll is in sight, and the page moves what is chosen out from under them; *Done* gives the whole roll back (Cycle 322).

| Key | What it does |
|---|---|
| Left, Right | the note before or after, also in the next bars |
| Up, Down | a semitone higher or lower |
| Shift + Up, Down | an octave higher or lower |
| Shift + Left, Right | one step shorter or longer |
| T | change the steps: sixteenths, eighth triplets, sixteenth triplets |
| Shift + T | make three chosen notes one even triplet |
| Delete | delete the note |
| Ctrl + Z, Ctrl + Y (Cmd on a Mac) | undo, redo |
| N | propose a note or drum hit after the chosen one |
| D | the nearest drum hit, or a first one in a score without drums; then Left and Right walk through the hits, and Shift moves one |
| C | write the chords of the bar |
| Q | the next doubtful note |
| Shift + Q | the next doubtful chord |
| 1, 2, 3 | on a doubtful chord: write the first, second or third of the offered ones |
| Enter | on a doubtful note or chord: it is right, and on to the next one |
| Space | play the bar of what is chosen, and stop it |
| Escape | choose nothing |

A chosen note sounds, and so does each new pitch, so a wrong note can be put right by ear. Notes stay silent while music plays; *Notes sound* at the roll switches the tones off in this browser.

Notes that may not have been played are [doubtful](struck-notes.md#doubtful-notes) and drawn paler. On the notation page they have [grey noteheads](local-score-notation.md#doubtful-notes-in-grey). *Check the doubtful notes* goes to the first of them. Play its bar, then press *It is right* or *Delete*, and the next one is chosen. *It is right* takes the mark away and changes nothing else; like every correction it can be undone. With the keyboard: Q, Space, then Enter or Delete. *Leave out the doubtful notes* takes all that are left out of the score at once. [Doubtful chords](audio-chords.md#doubtful-chords) have a question mark. *Check the doubtful chords* goes through them in the same way, and each offers what it could be instead.

To add a missing note, press the empty place where it belongs. The roll marks the place, and below it stand its name, a length and the line it most likely belongs to; *Add* adds it. Until then nothing has changed. The arrow keys move the marked place, Enter adds the note and Escape leaves it. Every C has its name at the left edge.

**A line that was not heard.** *Line* also offers, marked as new, the lines the draft lacks: melody, bass and accompaniment, or lead vocal, bass and accompaniment when the stems were separated. The first note opens the line, and it becomes a part of its own in the notation and the downloads. A bass line gets its tablature. When a tune is written among the chords and the score has no melody, `M` starts one with the chosen note.

Drum hits and chords are corrected in the same place. Press a hit to change its drum, move it a quarter of a beat or delete it; press an empty place in the drum lane to add one. Press above the notes to write the chords of a bar. There is a field for each beat (each dotted quarter in 6/8 and 12/8): write a chord where it starts and leave the other beats empty, and an empty beat keeps the chord before it. With all of them empty the bar has no chord. The table has the same fields.

**A riff in other bars.** When one bar of a line is right, choose a note of it and open *Copy the bass of bar 1 to other bars* (or the melody, or the accompaniment). Choose one, two or four bars and name the bars that get them. There the line gets the same notes on the same strings and frets, in place of those it has; the other lines stay. Longer patterns repeat in their order, and a bar in which the line rests is copied as a rest. Notes that were right already keep their recorded time. One undo takes the whole copy back. [Drums](drum-timing-corrections.md) are copied in the same way.

**When the song is counted again.** What you write on a beat stays with its moment in the recording: notes, drum hits, and the bars of a line or of the drums that you filled or copied. Move the bar lines, set another tempo or time signature or mark a shorter bar, draft the song again, and a note that you wrote is still heard at the same time, on the beat and with the length that it has there. At half the tempo a length can become shorter than a sixteenth; the note then gets the nearest length. What has no place in the new count, such as a sixteenth that would fall between two sixteenths, is listed as not applied and changes nothing. A chord stays over the music it was written for, also when that is now part of two bars, or two bars long. A key signature or a section goes with its bar line when that moved by less than about half a bar. A bar whose chords you found right stays checked only where the whole bar was heard.

Measured on 39 made-up songs in many styles with 659 written corrections. After the bar lines were moved by one beat or by half a bar all of them were at their moment, before this none. After the tempo was doubled 335 of 336, and halved 506 of 509, before this none. In 6/8 instead of 4/4, where the beats divide differently, 493, and 153 were listed as not applied. Of 238 written chords all were at their moment after the bar lines were moved, before this none; after the tempo was doubled 123 of 123 (before 1), halved 180 of 184 (before 69), and in 6/8 179 of 238 (before 71).

**Triplets.** Choose the three notes, press *Even triplet*, and they stand evenly over their beat, or over two beats when they took longer than one. They have to follow each other within two beats of one bar; notes that start together count as one. To write a triplet note by note, set *Steps* to eighth or sixteenth triplets: moving, lengthening and pressing an empty place then go by thirds or sixths of a beat, and *Length* has triplet notes in it. A note on a third of a beat keeps its place when its length changes. Scores in 6/8 and 12/8 divide the beat in three already and have no such steps, and neither has the drum part.

*Earlier* and *Later* move the start by one step, a quarter of a beat unless triplets are chosen. All of these are the same corrections as in the table: they never touch the prediction, and each can be undone.


The draft score's *Edit in a table* controls include a Timing disclosure per pitched
note. Bar and Beat are one-based in the interface; Duration is measured in
quarter-note beats. Enter quarter-beat steps (one sixteenth note), or 0.33 and
0.67 for the thirds of a triplet, then Save timing. This is a musician's explicit edit, not a claim that inference detected
sixteenth-note precision. Playback review still uses the original recording;
the piano roll and corrected JSON, MIDI and MusicXML use the edited notation.
Cross-bar holds export with ties through the existing exporter.

The existing correction endpoint accepts this strict operation:

```json
{"op":"set_note_timing","target":{"noteId":"p_c"},"measureIndex":0,"beat":0.25,"durationBeats":1.5}
```

The surrounding request includes the current expectedRevision, exactly like
pitch edits. The bar index and local beat are zero-based in JSON. The operation
is stored in the existing schema-1 correction log; no database or score schema
migration is needed. Old operation kinds remain valid. Older app versions do
not understand the new kind and must not rewrite this log after a downgrade.

The target is a raw event ID, stored with the note's line, pitch and time. Only quantized notation placement changes;
raw seconds, raw beat coordinates, fractional pitch, confidence, source warnings
and original quantization-shift evidence remain untouched. The review report
includes the original quantized start/duration. The saved prediction file is
immutable; original exports, undo, redo and reset remain available.

Starts and durations must fit existing bars: local beat is less than the meter,
duration is positive, and the end cannot extend beyond the saved score. No
clipping, new empty bars or missing-note insertion is performed. Duration is
bounded to 4096 beats; starts and ends are on sixteenths, thirds or sixths of a beat. NaN, infinity, booleans, strings and
unsupported fields are rejected. A timing edit overlapping another assigned
note on the same tablature instrument/string is refused, not silently refingered.
It does not repair pre-existing fingering conflicts or validate instrument technique.

On rebuild, the operation is reapplied to the same sounded note (its line, pitch
and time) and the bar it was made in, also when a new transcription or bar grid
numbers them differently. If the note, the bar or the requested extent no longer
exists it is reported as not applicable, never dropped or redirected. If the automatic grid
phase changes, a musician should review the corrected bar placement again.
Automatic inference warnings and tonal context remain evidence from the saved
prediction; corrections do not rerun those analyses.

This narrow change does not add notes, edit percussion timing, infer tuplets,
create an engraving view or change automatic rhythm/downbeat detection.

Validation includes focused timing/correction/API/frontend tests, full pytest,
compileall and browser JS syntax, a real browser keyboard/save/undo flow, and
the synthetic upload-to-score smoke with a timing edit and original hash checks.

## Without seeing the roll

The piano roll can be used with a screen reader. Tab goes to "Piano roll", the left and right arrow keys go from note to note, and each one is spoken: "E flat 4, bar 1, beat 3, 1 beat, melody, doubtful". `D` goes to the next drum hit, `C` to the chords of the bar and `Q` to the next doubtful note. A change says what became of the note, and Ctrl+Z takes it back. "Bar by bar" has the same notes as a table.

This was checked by recording what the page announces in Chromium. It has not been tried with a screen reader itself. If yours stays silent, please open an issue with its name.
