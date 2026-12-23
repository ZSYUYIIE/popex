## Why

A hard bar is checked and learned slowly. Some browsers hide a playback speed in their own audio menu, others have none, and on a phone the notation shows no audio controls at all. Where the menu exists, the speed is lost whenever another sound is loaded, so also after every correction heard in the written notes.

## What Changes

- "Speed" beside the player on a recording and in the notation: 100%, 75% or 50%, at the same pitch.
- It holds through a change of sound, of bars, and a correction.

## Impact

- Specs: `score-review`.
- Code: `app/static/app.js`, `app/static/score-notation-audio.js`, `app/templates/score-notation.html`, the two style sheets.
