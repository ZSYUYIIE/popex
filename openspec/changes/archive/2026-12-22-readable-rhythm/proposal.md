## Why

The exported MusicXML has no rests, no beams and no written note values. Gaps are invisible spacers, every eighth has its own flag, and a bar with nothing in it is blank. A player cannot see where the beats are. The README lists rests as part of the first release's standard notation.

## What Changes

- Gaps in the main voice of a staff become rests that show the beats, and an empty bar gets a whole-bar rest.
- Lengths that one note cannot show, or that hide the beat, are tied notes. Every note has its value and dots.
- Eighths and shorter are beamed by beat, by threes in 6/8 and 12/8.
- Drum hits last until the next hit or beat, so a backbeat is written in quarters.
- Rests break where a chord changes, so mid-bar chord symbols stand on their beat.
- The export size limit rises from 2 to 6 million characters, enough for the most notes and hits a score may hold.

Sounding times, saved scores and MIDI do not change. Older scores read better at once.

## Impact

`app/engraving.py` (new), `app/score_construction.py`, tests, documentation.
