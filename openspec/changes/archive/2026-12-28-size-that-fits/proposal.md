## Why

The full score of a band has six staves on a line, and the notation page drew them in the size meant for one part. In full screen on an upright tablet a page held one whole line of two bars, so a player had to turn the page every few seconds. A song of 92 bars took 24 screens there and 20 on a laptop, with staves 8 to 10 mm high. Printed ones are about 7.

The "Size" choice helped, but it was forgotten each time, so everybody had to find it for every song.

## What Changes

- A score of several parts starts small: about four bars on a line, 11 screens on the tablet and 9 on the laptop. One part starts in the normal size, as before.
- A size the musician chooses stays on the device, for parts and for full scores each.

## Capabilities

### Modified Capabilities

- `score-export`: the size of the music fits what is shown.

## Impact

`app/static/score-notation.js`, tests, docs. The size is kept in the browser, as other choices of this page are. No endpoint, schema, dependency or score changes, and printed sheets stay as they are.
