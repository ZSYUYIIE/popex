# The table of bars fits the screen

## Why

"Edit in a table" had four columns side by side. On a phone the notes were cut off in the middle and the drum hits were out of sight: 319 pixels showed a table 576 wide, and more while editing. On a desktop the columns were so narrow that "Timing" and "Delete" went to a second row under every note, although the spec promises one row of controls.

## What changes

- On a narrow screen a bar is read from top to bottom: its number and chords, its notes, its drum hits, its harmonic evidence. Nothing is cut off and nothing scrolls sideways.
- While editing, the drum hits stand below the notes at every width, so each note has all its controls in one row on a desktop. The controls are larger on a phone.
- Beats are written without empty decimals: "from beat 3", not "from beat 3.00".
