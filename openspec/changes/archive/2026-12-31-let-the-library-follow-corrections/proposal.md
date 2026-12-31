## Why

The row of a version in the song library says the key and the sections of the first prediction, also after the musician corrected them (#890). The comparison right below it, the notation page and the downloads say the corrected ones, so one page says two things about one version.

## What Changes

- A row says the key and the sections of the corrected score. The predicted ones stay on the recording and come back when the corrections are undone or reset.
- An open comparison and the rows follow a correction without reloading the page.

## Capabilities

### Modified Capabilities

- `song-library`: the library follows corrections.

## Impact

`app/db.py` (a small table that keeps the reading of a corrected score for one revision of its corrections), `app/main.py`, `app/static/app.js`, tests, docs. The library's answer keeps its shape.
