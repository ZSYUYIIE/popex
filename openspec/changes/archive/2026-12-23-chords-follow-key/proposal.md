## Why

Chord recognition gives chords inside the song's scale a small preference, which settles major against minor where the third is weak. It uses one scale for the whole recording. In a song that moves to another key, one part is then pulled towards the wrong chords. On the 17 songs of the 110 whole test songs that change key for good, 84.5% of the beats after the change have the right chord, against 92% elsewhere, and nearly all the errors are major written as minor on the right root.

## What Changes

- A song that moves to another key for good has one preferred scale for each part. The parts are found from the transcribed notes, with the rule the score's key signatures already use.
- A song that stays in one key is heard exactly as before.

## Impact

- Specs: `chord-symbols`.
- Code: `app/audio_chords.py` (`audio-chords-v7`), `app/key_changes.py` (the search takes any per-bar histogram).
- Saved chords stay readable; drafting again hears them anew.
