## Why
In whole drafts of made-up pieces in many styles a third of the written accompaniment notes is played by nobody, mostly an octave or more from a real note, and real notes are left out as echoes (issue 1083). Each note is judged before the tune and the bass are known, by trees that learned from pop and art songs.

## What Changes
- The notes beside the melody and the bass of a full mix are judged once more when these are known, by trees that learned from pieces in many styles.
- `stem-notes-onset-v68`.

## Impact
- Affected specs: transcription
- Affected code: `app/played_again.py` (new), `app/models/played-again-v1.json` (new), `app/note_model.py`, `scripts/train_played_again.py` (new), docs
- Scores made before stay as they are until a song is drafted again.
