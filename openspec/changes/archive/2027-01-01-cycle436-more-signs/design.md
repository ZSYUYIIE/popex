## Decisions

- The signs join the existing list of a note, so one note has one of them at a time and no new control is needed.
- One table in `app/playing_techniques.py` says where MusicXML keeps each sign.
- Scoops and falls are left out: the bundled renderer does not draw them, and the sheet would not show what the musician wrote.

## Measured

A made-up song with every sign passes the MusicXML 4.0 schema, and the bundled renderer draws each of them.
