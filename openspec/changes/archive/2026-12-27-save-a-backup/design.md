# Design

- **The database is copied with SQLite's backup function**, into the folder for temporary files, and is one file without a log.
- **The ZIP is written while it is sent.** A library can be larger than the free room on the disk. Nothing but the copy of the database is stored on the way.
- **The recordings of the copied database decide which files go in.** Model caches, compiled code and folders of deleted recordings stay out, and links are not followed.
- **Not while a step works.** A new score takes the place of the old file, so the database and the files could disagree. The page asks before it starts the download, because a refusal would otherwise be saved as a file.
- **Bringing it back is unpacking.** It needs no code that writes over a library, and works with the tools of every system.
