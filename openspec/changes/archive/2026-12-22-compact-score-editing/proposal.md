## Why

Correcting a draft is a defining-workflow step, and it is where a musician spends the most time. On main 20a9b72, in edit mode on a 1280-pixel-wide screen, the measure review is hard to use:
- bar 1 of a 13-bar synthetic song is 3,303 pixels tall, about 3.7 screens for one bar;
- each note's controls wrap over three lines (115 pixels per note on average);
- the table is wider than its panel (909 against 847 pixels), so the Harmonic evidence column is cut off behind a sideways scroll;
- every note from the full mix reads "Source Pitched Line", which is backend wording rather than the line the musician hears.

## What Changes

- While editing:
  - each note and each drum hit shows its controls in one compact, wrapping row of slightly smaller buttons (still at least 28 pixels tall);
  - the "Timing for G4" disclosure reads "Timing", with the note name kept for screen readers;
  - the harmonic evidence for a bar moves under that bar's chord input, beside the control it informs, and its separate column is dropped, so the table fits the panel.
- Notes from generic source lines name their line ("lowest line", "top line", "chord notes", "vocal stem", "bass stem", "accompaniment", "melody line") instead of "Source Pitched Line", in review and edit modes alike.
- Review mode keeps its columns. Nothing changes in saved data, corrections or the API.

## Capabilities

### Modified Capabilities

- `score-review`: adds the requirement "Compact editing layout".

## Impact

`app/static/app.js` and `app/static/styles.css` only.
