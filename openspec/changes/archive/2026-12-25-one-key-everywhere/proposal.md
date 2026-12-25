## Why

The card of a song says "5 sharps, B major or G# minor" when its home note is unsure. Other places do not follow that rule:

- The preview at the top of the start page says "Key G# minor", right beside the words "5 sharps".
- The library falls back to the first estimate, made before there is a score. In 9 of 15 drafted pop songs that estimate differs from the score. Song 067 of POP909 is listed in "F# major" while its score has five sharps, 064 in "F minor" while it has three flats.
- The comparison of two versions has two rows for it, "Tonal context" and "Key estimate (major/minor baseline)", and names a key in both.

On the same page, the file picker keeps saying "No file chosen" after a file is dropped on it, shows the keyboard focus only as a pale shade, and the links of a song's sections are spoken without the text they show.

## What Changes

- The preview, the library and the comparison say the key as the card does. With a score, the first estimate is not shown any more. Without one it is marked as a rough estimate.
- The library reads the key of scores saved earlier from the score when the app starts.
- The comparison has one row, "Key", also for a chosen key and for songs that change key.
- The file picker says once whether a file is chosen. File picker and checkboxes show the focus with an outline.
- The name of a section link begins with what it shows.

## Impact

- Specs: `song-library`, `score-review`, `recording-intake`
- Code: `app/tonal_context.py`, `app/db.py`, `app/main.py`, `app/library.py`, `app/static/app.js`, `app/static/styles.css`
