## Why

A note can only be added or moved to a line the score already has (#874). Where no melody stands out of a dense mix, or no bass was heard, the lead melody or the bass line with tablature cannot be written at all, although both belong to every score package. Since the drums of #870 can be written, the pitched lines are the last part that PopEx has to hear first.

## What Changes

- When a note is added or moved, the page also offers the lines that this kind of draft can have but does not: melody, bass and accompaniment of a full mix, or lead vocal, bass and accompaniment of separated stems.
- The first note opens the line. It gets the feel of the song, its own part in the notation, MIDI and MusicXML, and a bass line gets the tablature that is chosen for the recording.
- `M` and "To the melody" work also when the score has no melody yet.
- A line whose last note was deleted is fingered again when notes come back.

## Capabilities

### Modified Capabilities

- `score-review`: notes are added and moved to lines that were not heard.

## Impact

`app/score_corrections.py`, `app/main.py` (`openLines` in the saved score), `app/static/app.js`, tests, docs, README. No stored format changes: the same corrections as before name the line. An older PopEx reports them as not applicable and keeps them.
