## Why

A wrong note is found and put right by ear. On the piano roll a note is now changed with one press, but it is silent: to hear the new pitch the musician chooses "Written notes" further up, finds the bar and plays it.

## What Changes

- A note sounds when it is chosen, when its pitch changes, and when a missing one is proposed. It is a short plain tone made by the browser.
- It does not sound over music that plays. "Notes sound" at the roll switches it off, and the browser remembers it.
- With the keyboard on the roll, Space plays the bar of what is chosen with the sound chosen for the review, and stops it.

## Impact

- Specs: `score-review` (added requirement).
- Code: `app/static/app.js`, `app/static/styles.css`. No API change, no audio files, no dependency.
