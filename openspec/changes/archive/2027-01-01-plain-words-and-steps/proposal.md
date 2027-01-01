## Why

Opened, "Recording and steps" of a song of 57 seconds held more than two thousand lines: raw and interpreted times of single events, ranked candidates, confidence labels, voices, algorithm versions. None of it helps a musician to check a score, and the score, its doubts and the piano roll say the same in musical terms. Messages all over the page spoke of artifacts, backends, action URLs and raw events.

## What Changes

- Each step behind a draft is one line: its name, how far it is, a button to start, repeat or retry it, and its data as a download.
- What went wrong stands under the step, and what was there before is said to be kept.
- Messages and hints are short and use the words of musicians.
- "Choose the file again" works again.

## Impact

- Spec: interface.
- Code: `app.js`, `styles.css`. The page no longer loads the details of each step.
- No change to saved data, the API or the downloads.
