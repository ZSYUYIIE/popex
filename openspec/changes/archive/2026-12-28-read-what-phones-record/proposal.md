## Why

The file picker of the page offers every audio and video file, and then PopEx refuses most kinds of them by their name: the `.aif` mix that a music program writes, the `.opus` voice note of a messenger, the `.amr` or `.3gp` recording of a phone, `.wma`, `.mkv`. FFmpeg, which PopEx needs anyway, reads all of these. A musician had to find another program to convert them.

Since the page can be opened from a tablet or phone, its words are also wrong there: "From this computer", "drop them here".

## What Changes

- PopEx takes 16 more file name endings. What is inside is checked by FFmpeg as before, and the original file is kept.
- The page says "From a file", and speaks of dropping files only where there is a mouse.

## Capabilities

### Modified Capabilities

- `recording-intake`: more kinds of files.

## Impact

One list in `app/config.py` and its copies in the page, a word on the page, tests, README. No dependency, endpoint or schema changes.
