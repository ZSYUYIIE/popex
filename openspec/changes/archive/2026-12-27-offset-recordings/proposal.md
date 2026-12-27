# Recordings that lie beside zero

## Why

Some sound cards and old transfers record every sample a little beside zero. Nobody hears it, but every step that measures loudness counts the constant offset as sound. Tried with one song at half volume (level 0.016):

| offset | drum hits | notes |
| --- | --- | --- |
| none | 29 | 157 |
| 0.02 | 29 | 157 |
| 0.1 | 0 | 149 |

Worse, 20 seconds of nothing with an offset of 0.02 gave a score with 11 invented notes, instead of the message that PopEx hears no sound. In a sample of 770 real recordings, offsets reached 39% of the recording's own level.

## What changes

- The working copy of a recording is centred when its offset is more than a tenth of what sounds, each side by itself. The uploaded file stays as it is.
- Any other recording is used exactly as before, so its score stays the same.
