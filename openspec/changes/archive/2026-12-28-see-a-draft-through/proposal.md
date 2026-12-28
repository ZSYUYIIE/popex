## Why

The notation page writes a score again since Cycles 344, 347 and 348, but it does not see it through:

- it gives up after five minutes, or after one missed answer, although the draft carries on;
- until then nobody can choose another part or other bars;
- when the page is loaded again during the draft, it knows nothing of it;
- when the new score has fewer bars than the old one, the page says that the score is up to date and still shows the old music.

- An old score needs its notes heard anew, not only its chords. For long songs and on slow computers that takes more than five minutes.
- Fewer bars: with a score that goes from 2 bars to 1, `score-notation.js` ends with the status "The score is up to date", while drawing had failed with "That bar range no longer exists".

## What Changes

- The notation page waits as long as the draft runs, and bears with missed answers.
- Meanwhile the old score can be read and played, and another part or other bars can be chosen. Only what would write the score again waits.
- A draft that already runs is followed when the page opens.
- Whoever saw all bars of the old score sees all bars of the new one.

## Capabilities

### Modified Capabilities

- `score-review`: a draft is seen through on the notation page.

## Impact

The notation page's script and style, tests and docs. No endpoint and no stored data changes.
