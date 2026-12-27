# Design

- **Which bars.** `same_music.repeats(document)` gives for every bar the others with the same music, by the rule that offers chords (`same-music-v1`). It reads the prediction, so corrections do not change what counts as a repeat. It takes about a millisecond for a song and is not stored: the saved view has it as `sameMusic` per bar.
- **Which note.** The page looks for the same pitch, line and place in the bar in the score as it stands. A note that was changed together with its repeats therefore still has them, and two presses on "Higher" move all of them twice. A repeat that was corrected by itself is no longer the same note.
- **Saved** by the endpoint for several notes: all or none, one `step`, one undo. A string and fret can now be part of such a step.
- **Doubtful with doubtful.** Where a doubtful note is wrong, its doubtful repeats are wrong too in 89% of the cases, the ones PopEx was sure of only in 63%, and a third of those are right. So a doubtful note leaves the sure ones alone. Once changed, notes go on with those that were changed with them.
- **Off by default.** One in twenty doubtful repeats of a wrong note is right. A ticked box says so in words, by the bar numbers and by the outline, and Undo takes all of it back.
- **Left out if it cannot go along.** A repeat that cannot be moved, for example past the end of the song, stays as it is; the message counts what was changed.
