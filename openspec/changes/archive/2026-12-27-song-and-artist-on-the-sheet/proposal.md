# One name for the song, and who it is by

## Why

A recording filed in the library as version "live" of "Midnight Train" is downloaded as `Midnight Train (live).musicxml`. The notation page, its printed sheets and its PDF call the same score by the name of the recording, for example "03 Track 3".

A sheet of music also says who the song is by. PopEx knows it, from the library or since Cycle 315 from the file, and says it nowhere on the page, on paper or in the MusicXML file.

## What Changes

- The notation page, its title in the browser and the printed sheets carry the name the downloads have.
- Artist or credits stand beside it on the page, in the heading of every printed sheet, and in the MusicXML file as its artist.
- They come from the song in the library, or else from the uploaded file. The channel of a video is not named.

## Impact

- Specs: `score-export`
- Code: `app/score_name.py`, `app/main.py`, `app/score_construction.py`, `app/static/score-notation.js`
- API: the saved score has a new field `name` with `title` and `by`.
