## Why

The drums of a bar can be copied to other bars, a riff or a bass pattern cannot (#878). Pop songs repeat such figures for whole verses. Whoever has put one bar right, with its tablature, has to write every other bar note by note.

## What Changes

- With a note chosen on the piano roll, the page offers to copy its line in that bar, or in two or four bars from there, to a range of bars.
- Each of those bars gets the same notes on the same strings and frets, in place of those of that line. The other lines stay.
- Notes that were already right keep their recorded time and confidence, and are no longer doubtful.
- The copy is one step for undo and redo.

## Capabilities

### Modified Capabilities

- `score-review`: a line is copied to other bars.

## Impact

`app/score_corrections.py` (new correction `set_bar_notes`), `app/static/app.js`, tests, docs, README. Saved predictions do not change. An older PopEx cannot read a correction log with the new correction.
