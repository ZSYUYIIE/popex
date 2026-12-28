## Why


Two different songs can have one title. When a recording is added to the library, PopEx reuses the song with that title without asking, whoever it is by. A recording of "Hello" by one artist is then filed as a version of "Hello" by another and compared with it. There is no way to say in the form that it is another song.

The other way round, **Add song** makes a second "Hello" that nobody can tell from the first, and later recordings go to the first of the two.

`POST /api/jobs/{id}/library` with "Hello" and the credits "Ben Hale" returns `createdSong: false` and the song by "Ada Moss" (`app/main.py`, the first song whose title key matches). `POST /api/compositions` with the same title twice returns 201 both times. The list under **Recording version** then has two groups called "Hello".


## What Changes

- The forms that file a recording ask **Which song of this name?** as soon as the title is in the library: "The one by Ada Moss" or "Another one, not in your library yet".
- Of several songs with the title, the one with the same credits comes first, in the suggestion and when filing by title.
- A second song of that name needs credits that differ from those of the first. That holds for filing and for **Add song**.
- Where two songs share a title, lists and summaries name who they are by.

## Capabilities

### Modified Capabilities

- `song-library`: songs that share a title.

## Impact

`app/song_names.py`, `app/main.py` (`songId` and `newSong` in the request that files a recording, 409 from both endpoints that create a song), the start page, tests and docs. No stored data changes; a request without the new fields works as before, except that the song by the same people is preferred.
