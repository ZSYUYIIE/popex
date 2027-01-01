## Why

The start page is a landing page, a form, a list of full cards, a library and an explanation in one long scroll. A musician who comes back wants one thing: their recordings. Music apps open on a list with key, tempo and length, and keep everything else one press away.

## What Changes

- The start page is a list. Two tabs, Recordings and Songs, one search for both, and one button, "Add recording", that opens a short dialog.
- Each recording takes one line: name, whose version, key, tempo, length, or how far its draft is. The name opens the notation; "Edit" opens the recording.
- Every recording has a page of its own at `/jobs/<id>`, where it is reviewed and corrected. Links from the notation lead there.
- Theme, backup and the address for a tablet move into a "Settings" menu.
- **Removed:** the landing page with its example score, the explanation of the steps, and the cards that open in the list.

## Impact

- Affected specs: interface, song-library, recording-intake, score-review
- Affected code: `app/main.py`, `app/templates/`, `app/static/app.js`, `app/static/styles.css`, `app/static/score-notation.js`
- No change to data, drafts or the API
