# Every way to print gives proper pages

## Why

The notation page lays the music out on A4 or Letter pages when "Print or save as PDF" is pressed. Most people press Ctrl+P (⌘P on a Mac) or use the browser's menu. On main that prints the page as it stands on the screen. For an 87-bar score on A4: two empty pages first, the right end of every line cut off, and staves cut in two between pages.

After the button was used once, Ctrl+P printed those pages again, on the old paper size when another was chosen since.

## What Changes

- Ctrl+P, ⌘P and the browser's own menu print the same pages as the button, for the bars, the part and the paper chosen now.
- "Print every part" still prints every part.
- When the pages cannot be laid out, the music as shown is fitted to the width of the paper and follows the title.

## Impact

- Specs: `score-export`
- Code: `app/static/score-notation.js`, `app/static/score-notation.css`
- No change in the API, the score or the downloads.
