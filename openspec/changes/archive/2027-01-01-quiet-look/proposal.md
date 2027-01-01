## Why

The musician finds the interface annoying. On main every page is almost black with an orange glow, grain over everything, gradients, pill buttons and three typefaces. Orange marks buttons, links, the melody, chosen notes and the playhead alike, so colour says nothing about the music. Soundslice, Moises and MuseScore keep the surroundings neutral and let the score be the loudest thing on the screen.

## What Changes

- One neutral visual system for every page: ink on paper, and its dark counterpart. Glow, grain, gradients and pills are gone.
- Yellow is a highlighter: it only marks a place in the music, such as the bar that plays or a chosen note. Part colours only stand for parts.
- One typeface instead of three. Two fonts and their license file are removed.
- Without a choice, the system decides between light and dark. A choice made earlier is kept.

Not in this change: layout and wording of the pages. They follow in changes of their own.

## Capabilities

### New Capabilities

- `interface`: how the pages look and speak, whatever they show.

## Impact

`app/static/styles.css`, `score-notation.css`, `theme.js`, the three templates, the theme choice in `app.js`, `THIRD_PARTY_NOTICES.md`, tests, README status. No data or API changes.
