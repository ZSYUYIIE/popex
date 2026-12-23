## Why

On whole test songs, the root of a chord is right for 97.5% of the beats but its type, suspended chords included, for only 86%. Major chords outside the scale become minor, because the preference for the scale was set when the notes were less reliable. Diminished chords are always written as minor or major. Since the last cycles the transcribed notes hold far fewer overtones and echoes, so they can say more.

## What Changes

- Diminished chords are named.
- The transcribed notes count a little more than the sound, bass notes as much as the others, and the preference for the scale is halved where there are notes.
- Suspended chords stay out: no rule on the notes was right more than three times in five.

## Impact

- Specs: `chord-symbols`.
- Code: `app/audio_chords.py` (`audio-chords-v8`). Saved chords may hold the new symbol `dim`; older ones stay readable.
- MusicXML already writes `dim` as a diminished harmony.
