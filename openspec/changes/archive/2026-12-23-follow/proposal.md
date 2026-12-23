## Why

The bar that plays is shaded, but the notation page stays where it is (#341). A full score of 24 bars is about three screens long, so the music soon plays below the window, and a player would have to scroll with a hand they need for the instrument. Before the first Play the page also says that playback is outside the bars shown.

## What Changes

- While the shown bars play, the page keeps the line of music that plays in view.
- "Follow" switches it off and is remembered in the browser. A musician who scrolls takes over until the next Play.
- Before the first Play the line under the controls says at which bar playback starts.

## Impact

- Specs: `score-export`.
- Code: `app/static/score-notation.js`, `app/static/score-notation-audio.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`.
- No API or stored data changes.
