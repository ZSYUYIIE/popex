## Why

On a phone (390 by 844) the notation page shows no music on its first screen. Title, facts, menus, section buttons and a description fill it, and the player covers the lowest quarter. A musician with the phone on a stand scrolls past all of it to see bar 1. "Review and correct" has the same trouble: number tiles, notes and settings come before the player, which starts four phone screens down and one and a half on a desktop.

## What Changes

- On a phone the choices of part, size, version and bars fold into one line that names them, and the player takes one line of controls. Half of the first screen is music.
- The review leads with listening and the piano roll, then the corrections and the bars, the review notes and how the song is counted.
- The number tiles are gone: the card above has bars, tempo and time signature already. One line says the drum hits, a swing feel and when the draft was made.
- The note about a beat that was first counted twice as fast says what decided it, for every song. It used to say that hardly anything plays between the beats, which is not so for songs whose groove decided it.
- A score that an earlier version of PopEx drafted is no longer said to be out of date because a choice was changed.

## Impact

- Specs: `score-export`, `score-review`.
- Code: `app/templates/score-notation.html`, `app/static/score-notation.css`, `app/static/score-notation.js`, `app/static/app.js`, `app/score_api.py` (one note).
