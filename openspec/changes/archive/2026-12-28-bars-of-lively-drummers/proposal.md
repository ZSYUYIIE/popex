# Bars of lively drummers

## Why

With real drummers, bar lines were still wrong in 6 of 41 pop songs after Cycle 330, and in 9 of 48 others. The trees that weigh the ways to count a song (`groove-bars-v1`) had met only drummers who repeat a few bars evenly. When the tracked beats lie halfway between the real ones, v1 notices it in 99% of passages with such a drummer, but in 76% with real ones.

These trees were also taught by 880 songs, among them most that PopEx is measured with. Every other model leaves those out.

## What changes

- `groove-bars-v2`: half of the made-up drummers are the lively ones of Cycle 329, and hi-hats under a kick or snare do not count, as in the app. 718 songs that PopEx is not measured with teach it.
- A beat that slides is judged in one count twice as fast instead of two counts side by side.

## Not in this change

`drummed-bars-v1` stays: taught by lively drummers it won one song and lost another. Slow songs counted twice as fast.
