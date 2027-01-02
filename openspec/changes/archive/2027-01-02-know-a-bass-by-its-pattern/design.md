## Decisions
- The look comes after the two that exist and gets their result as a sign, so the older model stays as it is.
- The pattern is the time after which likely bass notes come again best, between 0.8 and 5.2 seconds. No bar lines are needed, as they are not known at this step.
- The result is the average in log odds of the first look by itself and the last look together. With the last look alone, a slow 12/8 whose bass is barely heard went from 40 to 21% of its notes.
- Without soft notes and chances, as with older callers, the bass is chosen as before.
- Chord symbols take roots from the bass. Other weights for it in the chord reading change drafts with the old and the new bass alike, so they are left for a change of their own.

## Measured
Whole drafts of 41 made-up pieces: bass found 70 to 77%, written notes right 85 to 89%, 23 better and none worse; melody and bars the same, chords 74 to 72%. Twelve pop songs left out of the training: bass found 82 to 85%, right 83 to 90%, chords the same. See `docs/note-model.md`.
