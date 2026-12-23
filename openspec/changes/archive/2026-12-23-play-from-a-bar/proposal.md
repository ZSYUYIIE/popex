## Why

To hear the song from bar 23 of the notation, a musician finds "Bar 23" in a menu of all bars, presses "Play it", and hears that bar alone. There is no way to go on from there except the slider of the audio player, which counts seconds. On a phone the menu is not shown at all. In a page of sheet music the bar itself is where one expects to press.

## What Changes

- A click or a tap on a bar plays from that bar to the end of the shown bars. The bar under the mouse is marked.
- The player has the same for the keyboard: a bar and "From here"; "Play it" becomes "Only this".
- One line above the music says so.

## Impact

- Specs: `score-export` (added requirement).
- Code: `app/static/score-notation-audio.js`, `app/static/score-notation.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`. No API change.
