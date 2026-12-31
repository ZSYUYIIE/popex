## Why

The page counts a song's bars from the loaded score, which is loaded only once the review is opened. Until then no section name or start can be saved and no section can be started (#888).

## What Changes

- The number of bars comes from the summary, which is always there.

## Capabilities

### Modified Capabilities

- `score-review`: sections can be corrected without opening the review.

## Impact

`app/static/app.js`, tests.
