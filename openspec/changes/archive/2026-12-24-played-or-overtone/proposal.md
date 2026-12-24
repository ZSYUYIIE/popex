## Why

From a full mix the accompaniment is the weakest line. On 90 test songs 82% of its written notes are right and 70% of the played ones are written. Four in five wrong notes lie an octave from a right one: overtones written as notes. The largest group of missing notes are played octaves taken for overtones. The judge of these notes sees what the note model reports around a note. It does not see how loud the partials usually are on this instrument, nor how sure it is of the other notes.

## What Changes

- For a note an octave, a twelfth or two octaves above another, the partials both share are compared with those only the lower one has, and with what is usual for that pitch in the recording.
- Every note is judged twice, the second time knowing how likely the notes around it and the same pitch elsewhere are.
- One model judges the sure and the soft notes of a full mix. It is trained on 600 songs that may be used freely.

## Impact

- New `app/played_notes.py`, `app/models/played-notes-v1.json`, `scripts/train_played_notes.py`; `faint-notes-v1` goes. `stem-notes-onset-v27`; capability `transcription`. Notes from separated stems are judged as before. Older scores of a full mix are marked out of date (`full-lines`).
