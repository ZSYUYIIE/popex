## Why

`scripts/measure_pop_songs.py` compares the chords of a draft with those published with POP909. Of 26 chords in 40 songs with the right root and another third than published, 5 were diminished chords that PopEx had written correctly: the script took the published "dim" for minor and the written one for something else. In 12 more the song plays the third PopEx wrote and never the published one, since a program named those chords. A yardstick with such faults leads work to the wrong places.

## What Changes

- Diminished chords are compared with diminished chords.
- Where only the other third is played under a published major or minor chord, the played one counts. This holds whatever PopEx wrote.

## Impact

- Code: `scripts/measure_pop_songs.py`, a contributor tool. The app does not change.
