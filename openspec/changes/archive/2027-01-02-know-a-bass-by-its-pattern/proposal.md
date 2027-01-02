## Why
In soul, bossa nova, disco and samba 9 to 26% of the bass notes are heard by the note model and then left to the chords (issue 1077). The trees that choose the bass look at the sound of a note and at its neighbours, not at the pattern that a bass keeps to.

## What Changes
- A third look at the bass of a full mix compares each low note with the same place of the pattern before and after.
- The bass may take notes that were heard softly, as the melody may.
- `stem-notes-onset-v66`.

## Impact
- Affected specs: transcription
- Affected code: `app/bass_again.py` (new), `app/models/bass-again-v1.json` (new), `app/bass_line.py`, `app/note_model.py`, training scripts, docs
- Scores made before stay as they are until a song is drafted again.
