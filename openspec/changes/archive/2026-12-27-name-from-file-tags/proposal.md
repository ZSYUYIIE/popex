# Name a recording by what its file says

## Why

Music files nearly always carry the song's title and its artist. PopEx ignored both and used the file name. On main (40603cc), an MP3 called `03 Track 3.mp3` with the title "Quiet Harbour" by "The Test Band" becomes "03 Track 3": in the list, above the notation, on the printed page, inside the MusicXML and as the name of every download.

The same place had a second fault. The page offers "Rename" from the moment a file is added. A name given while the file was still being prepared was replaced by the file name when that step ended, without a word.

## What Changes

- An uploaded recording takes its name and its artist from the file. Without a usable title the file name is used as before.
- Placeholders such as "Track 03" and "Unknown Artist", and text in a broken encoding, are not used.
- When only the file name tells which version it is ("Yellow (Live in Osaka).mp3"), the name keeps that.
- The form that files a recording in the library starts with that artist.
- A name the musician gave is never replaced.

## Impact

- Specs: `recording-intake`, `song-library`
- Code: `app/file_tags.py` (new), `app/media.py`, `app/main.py`, `app/library.py`, `app/db.py`
- Recordings already added keep their names. Nothing is looked up online.
