## Order of the steps

Files and database cannot be deleted in one transaction. The order is chosen so that every stop in between leaves a state that is either whole or finished later:

1. The folder is renamed to `.removing-<id>` beside it. A rename within one folder works as a whole or not at all; on Windows it fails while a file is open, and then nothing has changed.
2. The row is deleted in a write transaction that checks again that no step works on the recording. The corrections go with it (`ON DELETE CASCADE`). If the row stays, the folder gets its name back.
3. The renamed folder is deleted.

At start, a `.removing-<id>` folder whose row is gone is deleted; one whose row is still there gets its name back. Names of any other form, and links, are not touched.

## Not chosen

- A bin to restore from: the audio would stay on the disk, which is what the musician wants to end.
- Deleting several at once: rarely needed, and one mistake would cost more.
