# Proposal

## Why

Printing the draft through **Print or save as PDF** on main (48e3d34) wastes the first sheet when US Letter is chosen: page 1 holds only the title line and the music starts on page 2.
- The laid-out first page (up to 255 mm of music) plus the title (about 18 mm) is taller than Letter's printable height (259 mm).
- The chosen paper size is not passed to the browser either. A score laid out for A4 but printed on the browser's default paper can break the same way.

A 13-bar score printed on 3 sheets instead of 2 in the browser walkthrough.

## What Changes

- Printing sets the page size to the chosen paper (A4 or US Letter, portrait, 10 mm margins), so the print dialog and a saved PDF use the paper the pages were laid out for.
- Each paper size gets a maximum page height that fits its printable area, and the first page leaves room for the title line.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `score-export`: adds the requirement that printed pages use the chosen paper and keep the music with the title.

## Impact

- `app/static/score-notation.js`, `app/static/score-notation.css`, `app/templates/score-notation.html` (an empty page-size style element). The notation page's policy already allows inline styles.
