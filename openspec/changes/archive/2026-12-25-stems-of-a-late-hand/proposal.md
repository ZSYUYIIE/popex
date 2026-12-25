## Why

When the right hand of an accompaniment is silent in the first bar, as in many intros, every note it plays in the rest of the score is drawn with its stem down, also those far below the middle line. Its whole-bar rest is written in a voice of its own (101). The notation renderer takes the first voice of a staff for the main one and the notes for a second voice below it.

## What Changes

- The rest of a silent staff is written in the voice of that staff's notes.

## Impact

- Specs: `score-export`
- Code: `app/engraving.py`. Saved scores are written anew each time they are opened or downloaded, so they get this without drafting again.
