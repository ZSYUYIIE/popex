## Decisions
- The same search as without taps is used (`bars_in_sections`). Only the beats come from the taps, and they are not smoothed.
- The first tap starts a bar even where that takes an odd bar between two parts.

## Measured
Note events of 45 made-up songs with drums, whose 14 middle bars were cut to three beats or stretched to five or seven, tapped by a program with 20 ms of spread. Bar lines that are right, on average: 90% with three beats (61 before), 94% with five (62), 92% with seven (47). At least 85% are right in 114 of the 135 songs, none before. All 100 songs in one time signature keep their bars. This is not a measurement on real recordings or human taps.
