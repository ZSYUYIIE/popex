## Why

Every download is called `draft-score.musicxml`, `draft-score.mid` or `draft-score.json`, and the files hold no title. In MuseScore, Sibelius or a DAW each song opens without a name, and the second song in the downloads folder becomes `draft-score (1).musicxml`.

## What Changes

- The MusicXML file has the song's name as its work title, and the MIDI file as the name of its first track.
- The files are named after the song: `Fast One.musicxml`, `Midnight Train (live) - Melody - for Trumpet in B♭.musicxml`.
- A recording that is filed in the library uses the song's name there, with the label of the version; any other uses its own.

## Impact

- Specs: `score-export` (added requirement).
- Code: `app/score_name.py` (new), `app/score_construction.py`, `app/db.py`, `app/main.py`. Saved scores do not change: the name is added when a file is downloaded.
