# Do not take ghost notes for a second backbeat

## Why
A rendered pop song at 94 (POP909 no. 752) is followed rightly and then written at 188. Its snare plays beats 2 and 4, and ghost notes on beat 3 made that look like a snare on every beat.

## What Changes
- A snare on every beat counts only when even and odd beats have about as many.
- `beat-grid-v55`.

## Impact
- Specs: score-drafting
- Code: `app/steady_drums.py`
