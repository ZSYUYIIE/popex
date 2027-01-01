## Why

The page of a recording is a tall card: badges, file facts, a column of headings, a paragraph for each block, two sets of the same buttons, and the piano roll only after all of that. Someone who wants to hear and fix a bar has to scroll past explanations.

## What Changes

- Name, whose version, key, tempo, time signature and length in two lines, with "Open notation" and one "Download" menu beside them.
- The sections, the controls to listen and the piano roll follow at once, over the whole width.
- Settings and everything else are one closed line each.
- What was just done is said in a note over the page instead of above the list.
- **Removed:** badges, the second set of buttons, the list of parts (its downloads are in the menu), and sentences that explain what a button already says.

## Impact

- Affected specs: score-review, score-drafting
- Affected code: `app/static/app.js`, `app/static/styles.css`
- No change to data, drafts, corrections or the API
