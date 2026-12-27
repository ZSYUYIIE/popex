# The piano roll speaks

## Why

A check of the pages with axe-core found no violation. Then the page was used with the keyboard alone, while recording what its live regions say:

- Going from note to note with the arrow keys was silent. Who does not see the roll could change a note, and hear that it was changed, but not know which one was chosen. The line that names it was drawn anew with every key, and a screen reader speaks of changes only in a place that was there before.
- The roll was a plain region, in which screen readers keep the arrow keys for themselves.
- The signs that open and close a section were read as "plus" and "minus".
- The file field was called invalid before anything was done.

## What changes

- One place on the page, always there, says what is chosen: "E flat 4, bar 1, beat 3, 1 beat, melody, doubtful". It also says when nothing is chosen, and at the first and last note.
- A roll that can be corrected has the role `application`, with a description of how to start.
- The signs have an empty name, and the file field is checked when it is sent, as before.
