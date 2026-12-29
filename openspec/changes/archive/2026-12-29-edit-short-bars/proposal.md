## Why

On 14ebfa6 the table labels a two-beat bar in 4/4 but offers beats 3 and 4 for adding notes and hits. The server rejects those positions. Moving an event to that bar leaves the same invalid choices in the timing editor.

## What Changes

Use the destination bar's length for beat choices and validation, preserving the existing steps for each score.

## Capabilities

### Modified Capabilities

- `score-review` — align table editing with the saved bar lengths.

## Impact

Browser controls, tests and help only. The saved prediction, correction protocol and piano roll stay unchanged.
