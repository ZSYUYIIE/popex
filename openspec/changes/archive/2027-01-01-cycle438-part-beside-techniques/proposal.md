## Why

Once a note of the bass or guitar TAB had a technique, every other part failed to open alone: the notation page said that the score could not be loaded, and **Print every part** and the MusicXML of one part failed. The export looked for the TAB part, which is not in the file of another part. Found while opening the melody of a song with a hammer-on.

## What Changes

- One part alone opens, prints and downloads whatever the other parts have.

## Impact

- One loop in `app/score_construction.py`, and tests for each part.
