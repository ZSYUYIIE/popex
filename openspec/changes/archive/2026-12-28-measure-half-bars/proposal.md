# Measure songs with half a bar

## Why

`docs/what-to-expect.md` says that 95% of the bar lines of a pop song are right. The songs behind that number never have a bar of two beats, because the script leaves such passages out. About a third of the POP909 songs have one. A musician with such a song expects more than PopEx delivers.

## What changes

- `scripts/measure_pop_songs.py --half-bars` takes passages around a bar of two beats that the chords on both sides confirm. Drums and bass start anew after it.
- The page says how good these drafts are, and what to do when the bars are off.
- `docs/beat-grid.md` records two ideas that were measured and do not help.

## Not in this change

The app behaves as before.
