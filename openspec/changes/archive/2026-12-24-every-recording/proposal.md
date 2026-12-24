## Why

The page lists the newest 50 recordings (#438). The others are on the disk and in the database, but nothing says so or leads to them. The recordings it does list are each a card of about 650 px, so after fifteen songs the library below them is ten screens away, and there is no way to find one by its name.

## What Changes

- All recordings are listed. The three newest, and those that are worked on, stand in full; the others are one line with date, length and a link to their notation, and open when their name is pressed.
- Twenty lines are shown, and the rest on request.
- From nine recordings on there is a field to find one, by words of its name, file or channel, without regard to accents and capitals.
- Links from the library open the line they lead to.
- The page asks for score details only of recordings that stand in full.

## Impact

- Specs: `recording-intake` (added requirement).
- Code: `app/db.py`, `app/static/app.js`, `app/static/styles.css`, `app/templates/index.html`. `GET /api/jobs` answers with all recordings instead of 50; its form is the same.
