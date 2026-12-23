## Why

Without separated stems PopEx leaves out many drum hits. In 32 famous pop songs it writes 62 to 68% of the kicks and 73 to 77% of the hi-hats; from stems it writes nearly all. The hits are heard as onsets, but bass and guitars cover them, so the evidence at that one moment is too weak. A listener knows such a kick by its thump under the hum of the bass, and by the clear ones a beat or a bar away.

## What Changes

- Every onset is also described by a close view of the lows, 32 to 248 Hz in steps of 11 Hz: before the hit, on it and while it rings.
- A second look weighs, for every onset, whether the same drum sounds half a beat, a beat, one bar and two bars away, and whether the onset sounds like the drums of this recording.
- A drum part of a full mix counts only where two kinds of drum keep coming back clearly. Within it, faint hits stay.
- Drummers in the generated training clips now vary what they play, so that a repeat is a hint and not a rule. A second free sound font plays one clip in five, and the solo pieces have sudden loud chords.
- Older scores with drum hits of a full mix are marked out of date.

## Impact

- Specs: `transcription`.
- Code: `app/drum_voices.py` and its model (`drum-voices-v3`), `scripts/train_drum_voices.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v17`), `app/score_pipeline.py` (reason `drum-rhythm`).
- The limits of evidence and the saved schema stay as they are.
