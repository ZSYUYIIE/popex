# Chords that cross a triplet

## Why

82 draft scores of pop songs were opened in MuseScore 3.2.3 for the first time. Nearly all arrived as written, but in the one song with triplets, four chords were broken: a note stood twice in one chord, with two lengths, and a tie led nowhere. Where a chord has to be written in several tied pieces, PopEx wrote all pieces of the first note, then all pieces of the next. In MusicXML a chord note belongs to the note before it, so the other notes landed on the last piece. The notation page reads the same file.

## What changes

- A chord in several tied pieces is written piece by piece, with every note in each.
- `scripts/check_in_musescore.py` lets a contributor repeat the check with MuseScore installed.

## Not in this change

- A key that one hand strikes while the other holds it. In 244 printed piano parts this is 0.39% of the notes, in PopEx's drafts 0.13%.
