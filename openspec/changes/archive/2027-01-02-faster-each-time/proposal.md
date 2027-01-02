## Why
A hard passage is practised slowly and then a little faster each time. Repeat goes round at one speed, so the musician has to let go of the instrument to change it (issue 1079).

## What Changes
- While Repeat is on, the player of the sheet music page offers "Faster each time": 5% more each round, up to full speed.
- The speeds of both players are in steps of 5%.

## Impact
- Affected specs: score-export, score-review
- Affected code: `app/templates/score-notation.html`, `app/static/score-notation-audio.js`, the speeds in `app/static/app.js`, one line of `app/static/score-notation.css`
