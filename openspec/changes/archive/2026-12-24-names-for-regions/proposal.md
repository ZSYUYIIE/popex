## Why

An automatic check of the pages (axe-core 4.10, WCAG 2.2 A and AA with best practices) in both themes at 1280 and 390 px finds two things. The parts of each recording, such as "Draft score", are named the same on every recording, so someone who moves by regions with a screen reader cannot tell whose they are. And on a phone's width the setup command for the stems scrolls sideways but cannot be reached with the keyboard.

## What Changes

- Each region of a recording is named with the recording: "Draft score, Fast One".
- The setup command can be focused and scrolled.

## Impact

- Specs: `score-review` (added requirement).
- Code: `app/static/app.js`. Nothing looks different.
