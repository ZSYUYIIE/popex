# Old drafts open

## Why

A draft was made with the last PopEx of each of the 27 earlier schema versions, and opened with today's. Drafts of 14 to 19 of them, depending on the song, could not be opened, exported or corrected: "The saved draft score could not be validated." Whoever updated PopEx lost sight of their scores and corrections until they thought of drafting again, which the message did not say.

- Since Cycle 214, a draft without the list of other chords was refused, because the value used in its place was a tuple and not a list. That was every draft from before it with a chord.
- The saved name of a part was compared with the wording of today, and "Melody (top line of the full mix, draft)" has been reworded.

The tests did not see it: their old documents are built by hand, with the names of today.

## What changes

- Both are read again. Of the parts, their kind, source and number of notes are checked. Name and clef only have to be valid.
- A real draft of each earlier schema version is kept with the tests. It is opened, corrected and exported, and a test fails when a new schema version comes without one.
- If a draft cannot be read all the same, the message says that recording and corrections are kept, and to draft again.
- The README says how to update.
