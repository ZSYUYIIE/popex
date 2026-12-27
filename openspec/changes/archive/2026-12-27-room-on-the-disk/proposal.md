# Room on the disk

## Why

PopEx was run on a file system that fills up:

- When the disk filled while a recording was prepared, even the note that this had failed could not be saved. The recording was "processing" until PopEx was started again.
- When it filled while a score was drafted, the musician read "Editable interpretation could not be published safely." Nothing said that the disk was full.
- On a full disk, deleting a recording failed with "Internal Server Error", although that is what would help.

A minute of music takes about 11 MB for the copy that PopEx listens to and plays, and 4 to 5 MB for its draft. Half an hour is almost half a gigabyte.

## What changes

- Before a recording is taken, prepared or drafted, PopEx looks whether it fits, with 50 MB to spare for the database. If not, it says how much is needed and how much is free.
- A copy that breaks off half way is removed.
- On a full disk, deleting a recording removes its files first, which makes room for the database to note it.
- An uploaded recording that is too long says how long it is, as one from a link does.
