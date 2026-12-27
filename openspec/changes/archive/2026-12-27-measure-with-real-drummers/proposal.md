# Measure with real drummers and fast songs

## Why

Drafts of pop songs are measured with a made-up drummer who plays evenly, so nobody knew how PopEx follows a real one. And the scripts read every song faster than 120 beats a minute as 120: of two tempo marks at one place, they took the smaller number of microseconds for the earlier one. 37 songs were left out because their beats seemed wrong, and the documentation blamed the dataset.

## What changes

- `scripts/train_melody_line.py` reads the later of two tempo marks at one place, so fast songs are right.
- `scripts/measure_pop_songs.py --drummers` lets drummers of the Groove MIDI Dataset (CC BY 4.0) play to the songs. Takes that do not say where their bars are, are left out.
- `docs/what-to-expect.md` says how PopEx does with both, and that the mistake was ours.

PopEx itself does not change. The dataset is used for measuring only.
