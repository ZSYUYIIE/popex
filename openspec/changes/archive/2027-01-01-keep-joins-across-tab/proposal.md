## Why
A slur written on the melody was refused once the melody got a guitar TAB, and the accent or fermata of the same correction was lost with it (issue #1044).

## What Changes
- A slur on a line with a TAB is a hammer-on or pull-off where another fret follows on the same string, and is left out elsewhere.
- A hammer-on or pull-off on a line without TAB is a slur. Bends, slides, taps and the like are left out there.
- The other sign of the note stays in every case.

## Impact
- Affected specs: tablature
- Affected code: app/playing_techniques.py, app/score_corrections.py, app/written_for.py
