## Why

When a draft is ready, the recording's card still tells how it was made (#327). The only filled button is "Draft again", "Open notation" is a plain link beside it, five finished steps and two "Ready" boxes fill most of the card, and the key, tempo and time signature are not on it. A musician came for the score.

## What Changes

- The card of a finished score opens with its key, tempo, time signature and length, then "Open notation" as the main action and the downloads beside it.
- The finished steps and "Draft again" move into a closed part, "Draft it again".
- An out-of-date score says so, and "Draft again" becomes the main action. While a draft runs or after it failed, the steps stay in sight as before.
- The library's search box looks like every other field, and keyboard focus stays on the draft after drafting starts.

## Impact

- Specs: `score-review`.
- Code: `app/static/app.js`, `app/static/styles.css`. No API or stored data changes.
