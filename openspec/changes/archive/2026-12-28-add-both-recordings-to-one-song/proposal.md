## Why

The usual way into the library is two recordings of one song, a studio take and a live one, neither filed yet. PopEx recognises them by their sound and says so, but then leaves the work to the musician: open the first form, press **Add to library**, open the second form, press it again, with the advice "Add both under the same title to keep them together".

A walk through this on current main showed three smaller things on the same path. "(studio)" in a name is not recognised as a version, although "(live)" is, so the pair is listed as one version with a label and one without. After adding, the keyboard focus falls back to the top of the page, because it is sent to a button in a closed panel. And on a song's card the field for a new arrangement, which few songs need, stands before **Compare versions**.

## What Changes

- When the recording that sounds alike is in no song either, the form has a second button, **Add both to this song**. It files this recording as the form says and the other with the version and label its own name suggests.
- If the second one cannot be added, the page says which was added and why the other was not.
- "Studio" in brackets and "studio version", "album version", "studio take" and "studio recording" are read as a studio version. A song called "Studio" stays one.
- After adding, the focus is on the recording's version line.
- **Compare versions** stands above **New arrangement**.

## Capabilities

### Modified Capabilities

- `song-library`: recordings recognised by their sound can be filed together.

## Impact

`app/static/app.js`, `app/static/styles.css`, `app/song_names.py`, tests and `docs/song-library.md`. No new endpoint, no stored data changes.
