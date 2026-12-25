## Why

A draft now marks the notes that may not have been played, but a musician has to find them by eye among all others, bar by bar, and has no way to say that one is right. In a real recording of little more than two minutes there are more than 500 of them. The panel under the roll also calls a B flat "A#3" in a song in B flat.

## What Changes

- "Check the doubtful notes" goes to the first one, and "Next" (Q on the keyboard) to the next in the order of the music, over the bars and back to the start.
- A doubtful note first asks whether it is right: listen to its bar, say "It is right" (Enter), or delete it. Then the next one is asked about by itself.
- "It is right" is a correction like any other: it takes the mark from the note, changes nothing else, and can be undone.
- The legend says what the paler notes are, and notes are called what the score calls them.

## Impact

- Affected specs: score-review
- Affected code: `app/score_corrections.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`
