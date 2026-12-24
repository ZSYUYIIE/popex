## Why

A draft misses notes. Since Cycle 149 a wrong note is corrected on the piano roll, but a missing one is still added in the table: choose the bar, type the name with its octave, choose the beat and the length. The place is visible in the roll as a gap; its pitch has to be counted from the next note, because the rows have no names.

## What Changes

- A press on an empty place of the roll proposes a note there. The roll marks it, and the panel names it and asks for its length and line, with the likely line chosen. "Add" adds it; nothing changes before.
- With the keyboard, N proposes a note after the chosen one; the arrows move the proposal, Enter adds it, Escape leaves it.
- An added note is chosen, so it can be moved at once.
- Every C of the roll has its name.

## Impact

- Specs: `score-review` (added requirement).
- Code: `app/static/app.js`, `app/static/styles.css`. It is the `add_note` correction the table sends; no API change.
