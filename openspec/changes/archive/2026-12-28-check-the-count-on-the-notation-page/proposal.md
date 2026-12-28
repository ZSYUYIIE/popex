## Why

Where the tempo moves and nothing confirmed beat 1, the bar lines of about one in four drafts are clearly off, and every note, rest and tie is written by them. The card of the recording says so and plays the count. The notation page, which "Open notation" at the top of the start page leads to, says nothing: it shows, plays and prints the music as if the count were settled.

A musician who has heard the count and finds it right cannot say so either. The card asks again on every visit until something is corrected.

8 of 17 whole songs of the local test set carry the warning (`checkCountFirst`). `app/static/score-notation.js` does not read the field. In song 346, which is one of them, the bars start on beat 3; its notation page offers no hint and no way to the setting.

## What Changes

- Above the music, the notation page says **Check the count first** under the same conditions as the card, with **Hear the count**, **The count is right** and a link to the bar lines.
- The card has **The count is right** too. The browser keeps the answer for this draft; a new draft asks again.
- `/#bar-lines-<recording>` opens the review where the bar lines are moved.

## Capabilities

### Modified Capabilities

- `score-review`: the question is asked on the notation page as well, and can be answered.

## Impact

The scripts, styles and templates of both pages, tests and docs. No endpoint and no stored data change.
