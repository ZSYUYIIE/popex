## Why

Drums can be written where none were heard, but only one hit at a time. A plain beat has about 12 hits a bar, so 80 bars take close to a thousand presses. A groove that was heard well in one verse and badly in the next has to be mended bar by bar.

## What Changes

- With a drum hit chosen on the piano roll, the drums of its bar, or of two or four bars from there, can be copied to a range of bars.
- A new correction, `set_bar_drums`, says which hits one bar holds. A copy is one such correction for each bar, made, undone and redone as one step.
- Hits that already stand where the groove has them stay as they are, with their evidence. The others of the bar are left out, and the missing ones are added.

## Capabilities

### Modified Capabilities

- `score-review`: the drums of a bar are copied to other bars.

## Impact

`app/score_corrections.py`, `app/static/app.js`, tests, docs, README. No new endpoint, no score schema change. An older PopEx cannot read a log with the new correction and must not rewrite it.
