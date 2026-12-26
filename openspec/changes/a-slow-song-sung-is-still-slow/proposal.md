# A slow song that is sung is still slow

## Why

Without a drummer the notes alone say whether the tracked beats are quarters or eighths. Measured on 41 songs by Cycle 260, that worked for songs played cleanly by instruments (33 right) and hardly for others: 28 are right when a voice sings the tune, 17 when the recording is finished as in a studio, and 17 with both. Nearly all the others are written exactly twice as fast: ballads at 54 to 78.

The trees that decide it learned from written songs whose notes a script had lost and moved. What PopEx really hears of a voice or a finished recording is different, and they never saw it.

## What changes

- `pulse-level-v2` also learns from what PopEx hears of 709 recordings without drums. The training script plays them, with instruments or a made-up singer, half of them finished, and has PopEx draft them. No song that PopEx is tested on is among them.
- Older drafts without drums that may be twice as fast are marked out of date.
- `scripts/train_pulse_level.py` can keep what was heard, so that it need not be heard twice.

## Not in this change

- Songs whose tracked beats are neither quarters nor eighths, because the tracker lost the beat.
