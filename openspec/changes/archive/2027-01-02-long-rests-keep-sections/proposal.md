## Why
The renderer joins silent bars into one long rest and drops the letter of a section that starts inside it. The shaded bar also disappears there while the recording plays (issue #1055).

## What Changes
- A long rest is cut where a section starts, on the screen and on paper.
- It stays shaded while any of its bars play.

## Impact
- Affected specs: interface
- Affected code: app/static/score-notation.js, app/static/score-notation-audio.js
