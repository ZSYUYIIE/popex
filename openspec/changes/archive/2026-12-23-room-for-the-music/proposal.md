## Why

On a laptop with a window of 1280 by 800 the notation page shows 172 pixels of music: the top two staves of the first line. The rest is taken by the title, the choices, two rows of sections with a note, and two rows of playback controls. A phone shows 510 pixels, because its page was made for it.

## What Changes

- The name of the song and its facts share one line, the sections one line that slides sideways, as on a phone. The note about the letters stands below the music.
- The playback controls are one line. The browser's slider in seconds stays only where there is room; every bar can be pressed instead. After "Stop", "From here" goes on from the bar where it stopped.
- The empty space of a paper sheet above the first staff is left out on screen; printed pages keep it.

At 1280 by 800 the music gets 432 pixels, at 1440 by 900 it gets 532 (before: 272).

## Impact

- Specs: `score-export` (added requirement).
- Code: `app/static/score-notation.css`, `app/templates/score-notation.html`, `app/static/score-notation.js`, `app/static/score-notation-audio.js`. No API change.
