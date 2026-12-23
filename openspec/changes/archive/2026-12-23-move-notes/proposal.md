## Why

In a draft from the full mix, the tune, the bass and the chords are told apart note by note. On 110 whole songs with a known tune, 95% of its notes are heard but 82% are written in the melody; the rest sit in the accompaniment (#361). Such notes stand alone or in pairs: 87% of them are in runs of one or two. The musician can only delete a note and add it again elsewhere, field by field, which loses its timing evidence.

## What Changes

- While editing, each note has a choice of the score's lines. Choosing another one moves the note there.
- Its pitch, time and evidence stay. In a line with tablature it is fingered on a string that is free; in one without, its tablature goes.
- It is a correction like the others: applied at once, undoable, with the prediction kept and the old line named beside the note.

## Impact

`app/score_corrections.py` (operation `set_line`), `app/static/app.js`, tests, `README.md`. Capability: `score-review`.
