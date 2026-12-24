## Why

The accompaniment is the weakest part of a draft from a full mix: 59 to 69 of 100, where the melody and the bass reach 73 to 85. A quarter of its notes, mostly soft inner ones, never pass the limit of the note model. With a lower limit the model hears half of these, but ten wrong ones for each, so the limit alone cannot be moved.

## What Changes

- The note model's answer for a full mix is read a second time with a lower limit. What is new there is judged note by note: how it is struck, what else begins with it, whether it can be an overtone, and its tone colour.
- The ones that are probably played join the chords line. Melody, bass line and everything heard before stay as they are.
- A recording written as one line gets none.

## Impact

- New `app/faint_notes.py`, `app/models/faint-notes-v1.json` and `scripts/train_faint_notes.py`; `app/note_model.py`; `stem-notes-onset-v24`; capability `transcription`. Older scores stay as they are until drafted again.
