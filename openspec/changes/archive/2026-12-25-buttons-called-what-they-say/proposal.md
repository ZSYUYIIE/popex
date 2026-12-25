## Why

People who steer a computer by voice say what they see: "click From here". Some buttons and menus of PopEx carry a hidden name without the words on them. "From here" was called "Play from this bar on", "Play these bars" was called "Play bars 1 to 16", "Higher" was called "Raise C4 by a semitone". Saying the visible words did nothing (WCAG 2.1, 2.5.3 Label in Name, level A).

## What Changes

- Every button, link and menu is named by the words on it first. What it acts on, such as the note or the bars, follows.
- A test holds the review, its panels and both pages to this.

## Impact

- Specs: score-review
- Code: `app/static/app.js`, `app/templates/score-notation.html`
