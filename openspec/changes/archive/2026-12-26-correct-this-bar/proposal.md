## Why

A musician reads the notation, plays the recording and hears a wrong note in bar 23. The page offers *Correct it in recordings*, which leads to the list of all recordings. From there they look for the song, open its review, choose the bars and count to 23 in the piano roll. The way back, *Open these bars in notation*, is one press.

## What Changes

- The player of the notation page has *Correct bar 23*, always for the bar that plays, stands paused or is chosen.
- It opens the review of this recording at these bars, with the bar marked in the piano roll and the piano roll ready for the keys.
- The two older links on the page lead to the same place.

## Impact

- Specs: `score-review`
- Code: `app/static/score-notation.js`, `app/static/score-notation-audio.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`, `app/static/app.js`, `app/static/styles.css`
