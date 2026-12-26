## Why

The parts of a score are named in the terms of the program: "Melody (from the full mix, draft)", "Bass (draft, with TAB)", "Drum Kit (draft, broad voices)". These names stand before the first line of the full score, on the screen, on paper and in every notation program, and take about a quarter of that line. The notation page uses other names for the same parts, such as "Drum kit". And a sheet with a single part does not say that it is a draft at all when printed.

## What Changes

- Parts are named as a musician names them: Lead vocal, Melody, Bass, Guitar, Drum kit. The accompaniment stays labelled a reduction.
- The file says once, under the title, that it is a draft to check against the recording. A printed sheet says "draft" in its heading.
- The saved score keeps its stored names, so existing scores get the plain names without drafting again.

## Impact

- Specs: `score-export`
- Code: `app/score_construction.py`, `app/main.py`, `app/static/score-notation.js`
