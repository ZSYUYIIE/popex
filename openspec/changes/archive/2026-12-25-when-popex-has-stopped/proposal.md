## Why

PopEx runs on the musician's own computer, so it can be closed or crash while its page stays open. The page handles that badly:

- "Refresh" empties the list of recordings, which looks as if all work was lost.
- "Draft again" and other actions say "Failed to fetch".
- When PopEx runs again, the page stays as it is until it is loaded anew.

## What Changes

- A bar in the header says that PopEx has stopped, that the page goes on by itself once it is started again, and that nothing saved is lost.
- What the page shows stays.
- The page looks for PopEx every three seconds and goes on when it answers.
- Messages of failed actions name PopEx instead of a fetch.

## Impact

- Affected specs: recording-intake
- Affected code: `app/static/app.js`, `app/static/styles.css`, `app/templates/index.html`
