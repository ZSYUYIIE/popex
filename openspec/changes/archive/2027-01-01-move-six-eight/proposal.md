## Why
Moving the bar lines of a 6/8 score without drums by half a bar, which *Bar lines* offers because that is the usual mistake, puts every bar line half an eighth beside the notes (issue 987).

## What Changes
- Where eighths were followed, a marked bar line may lie on any of them, not only on those that start a quarter note.
- `beat-grid-v61`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/bar_path.py`
- Scores without a marked bar line do not change.
