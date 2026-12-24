## Why

Correcting a draft is the step that turns it into the musician's score, and it is the hardest one on the page. "Edit score" opens a table in which every note carries four pitch buttons, one or two menus, a timing form and a delete button: one bar fills a laptop's window, and the note that looks wrong in the piano roll has to be found again by its name and beat. The roll above the table shows the same notes and cannot be touched.

## What Changes

- A press on a note in the piano roll chooses it. What it is and what can be done with it stands right under the roll: lower, higher, an octave down or up, earlier, later, shorter, longer, its line and its tablature position, play its bar, delete, undo.
- With the keyboard on the roll, left and right walk through the notes, up and down change the pitch, Shift with an arrow changes the octave or the length, Delete deletes, Ctrl+Z undoes. The shown bars follow.
- Quick presses are saved one after the other, each on the score the one before it left.
- The buttons of the table are quieter. The table keeps every correction it had.

## Impact

- Specs: `score-review` (added requirement).
- Code: `app/static/app.js`, `app/static/styles.css`. The corrections themselves, their log and the API stay as they are.
