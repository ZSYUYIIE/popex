# Design

## One way that works everywhere

Shift and a press is what other programs do, but a phone has no Shift and nobody finds it by looking. So the panel of a chosen note has a button, and while several are being chosen a plain press adds or removes. "Done" or Escape ends it. A box is for the mouse only: a finger that moves over the roll scrolls it.

While notes are being chosen, a press beside them does nothing. Otherwise a slip would propose a new note and lose the choice.

## All or nothing

Each note gets the operation it would get alone, and they share a `step` (correction log schema 3, Cycle 312). If one note cannot go further, such as the first note of the song to an earlier beat, none is moved: a phrase should not lose its shape. "It is right" is for the doubtful notes among them, and the two buttons for the melody each take the notes they are for.

The server takes these operations only for notes, each note once, and at most 500 at a time.
