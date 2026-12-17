# Proposal

## Why

Profiled on main (f84368a) with four recordings (three of 30 s, one of 4 min), the recordings page downloads 23.7 MB before it settles, which takes 9.1 s. Every recording's full interpretation (15.6 MB for the 4-minute song), harmony segments (1.6 MB) and score with all measures (1.3 MB) is fetched on every load, although all of it sits inside each card's collapsed "Review, correct and see each step" section. A musician's library of twenty songs would download hundreds of megabytes on every visit, so the page stops being usable for normal work long before the library is large.

## What Changes

- On load and refresh, a recording card fetches only what a collapsed card shows: the step summaries already in the job list, and the score's light detail (sections, counts and timing, without measures) for the section strip.
- One full score is fetched for the hero piano roll.
- A recording's full step details (analysis, stems, notes, parts, harmony and score measures) load when the musician opens that recording's review section, and while one of its steps is running.
- Opening the section shows the panels as they arrive, as other loading states already do. The details stay cached while the page is open, and a refresh updates only the opened recordings.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `score-review`: adds the requirement that the recordings page loads step details on demand.

## Impact

- `app/static/app.js` only (loading and caching of step details); no API, data or schema change.
- Frontend tests that expect every detail to be fetched on load are updated to open the section first.
