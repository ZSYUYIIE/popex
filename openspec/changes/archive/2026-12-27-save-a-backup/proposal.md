# Everything in one file

## Why

Corrections are hours of a musician's work, and all of it lies in one folder on one disk. Nothing in PopEx or its README says how to keep a copy or how to take the library to another computer. A copy of the folder made while PopEx runs can lack the newest corrections, which SQLite may still hold in the log beside the database. With Docker the folder lies in a volume that no file manager shows.

The folder itself can be moved: a copy opened under another path showed the score, its downloads and its corrections, and a new draft used every finished step again.

## What changes

- "Save a backup" at the foot of the page saves one ZIP file with the recordings, scores, corrections and songs.
- A note in the file and a section of the README say how to bring it back, with and without Docker.
- CI saves a backup from the Docker container, empties the volume and brings the library back.

## Not in this change

- Joining a backup with a library that has recordings, bringing one back from the page, and backups by the clock.
