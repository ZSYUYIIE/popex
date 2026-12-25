## Why

PopEx accepts recordings of up to 30 minutes. Drafting one of 24 minutes on main took 610 seconds and 7.9 GB of memory, most of it in the first analysis, so a computer with 8 GB stops PopEx in the middle, every time it is tried again. Several steps also searched the whole recording for every note, so the time grew faster than the length.

## What Changes

- The beat, the tempo, the tuning and the key are measured from stretches of the spectrum instead of holding all of it, and so are the masks that tell chords from drums.
- The strongest frame left is taken from an order made once, not from a search through the whole recording for each note.
- An event looks for its beat among the beats around it, and checking saved harmony no longer sorts all notes for every chord.
- What is heard stays the same. 24 minutes now take 340 seconds and 5.0 GB, 12 minutes 151 seconds and 2.8 GB (225 seconds and 4.1 GB before).

## Impact

- Affected specs: audio-analysis
- Affected code: `app/analysis.py`, `app/audio_chords.py`, `app/note_model.py`, `app/event_alignment.py`, `app/harmony_artifacts.py`
- No version changes: saved analyses, notes and chords stay valid.
