## Why

Every chord, note, drum hit and section name of a draft can be corrected, but not its key signature (#360). On 110 whole songs 5% of the bars stand under a wrong one, three songs get none, and a change of key can be placed a bar or two off. A wrong signature puts accidentals on every line of every part.

## What Changes

- While editing, the musician chooses the key signature from a bar on. It holds to the next change of key.
- It is a correction like the others: applied at once in the notation and the downloads, undoable, with the prediction kept.
- Writing the key of the bars before a change takes that change back; writing the new key a few bars earlier moves it.

## Impact

`app/score_corrections.py` (operation `set_key`), `app/score_artifacts.py`, `app/main.py`, `app/static/app.js`, `app/static/score-notation.js`, tests, `README.md`, `docs/engraving.md`. Capability: `score-review`.
