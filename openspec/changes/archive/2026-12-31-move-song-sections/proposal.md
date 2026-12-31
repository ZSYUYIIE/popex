## Why

PopEx marks sections where the sound changes, and a musician can only name them (#884). A start that is a bar off, a section cut in two or a missed start cannot be corrected, and a song under 16 bars can have no sections at all.

## What Changes

- The start of a section can be moved, a section can be joined to the one before it, and a new one can start at any bar.
- A song without sections can get its first ones.
- Several changes of names and starts are saved, undone and redone as one step.
- Rehearsal marks, MIDI markers, section buttons and bar pages follow. The sections PopEx found stay beside the corrections.

## Capabilities

### Modified Capabilities

- `score-review`: the starts of sections can be corrected.

## Impact

`app/song_sections.py`, `app/score_corrections.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`, tests, docs, README. Saved predictions do not change. An older PopEx cannot read a correction log with the new corrections.
