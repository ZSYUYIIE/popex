## Why

Musicians draft from what they have: a phone in the rehearsal room, a live recording, an old copy. In such recordings the drums went missing, often all of them. In phone memos made from 16 pop arrangements, 3% of the kicks, 7% of the snares and 10% of the hi-hats were right, where the same songs with good sound reach about 90. Without drums, slow songs were counted twice as fast, so only 68% of the bar lines and 38% of the written places were right.

## What Changes

- A second set of trees, taught with phone recordings, halls and poor copies as well, gives a second opinion on a full mix.
- It is taken only when the usual trees miss most of a drum part that goes through at least 40% of the recording. All other recordings keep their hits.
- The transcription says when it was taken.
- `stem-notes-onset-v20`, new model `drum-voices-worn-v1`.

## Impact

- Affected specs: transcription
- Affected code: `app/drum_voices.py`, `app/percussion_transcription.py`, `scripts/train_drum_voices.py`, new `app/models/drum-voices-worn-v1.json` (1.2 MB)
- The model is made from clips the script composes, with the same two MIT sound fonts as before. No recording or dataset is involved.
