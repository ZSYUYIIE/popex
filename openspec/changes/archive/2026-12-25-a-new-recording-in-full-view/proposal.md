## Why

After a file or link is added, the page scrolls to the list of recordings and puts its first card right under the header. The line above the card, which says what is happening ("Evening Song: Finding the beat and key."), is half covered by the header on a wide screen, and the heading is out of sight. This is the first thing a new user sees after the first upload.

## What Changes

- The page scrolls to the heading "Recordings", as the link in the menu does, so that heading, message and card are in view.
- The message keeps some distance from the card.

## Impact

- Specs: `recording-intake`
- Code: `app/static/app.js`, `app/static/styles.css`
