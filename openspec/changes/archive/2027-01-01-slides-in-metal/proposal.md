# Mend more beats that slide to the side

## Why
In 6 of 56 made-up metal songs the followed beat slides half a beat to the side in the middle and stays there, so a third or more of the bar lines are wrong. Either the slide is not noticed, because the tracker wanders for more than six beats, or the music does not ask clearly enough for the repair.

## What Changes
- Slides over up to twelve beats are noticed.
- After a tracker wandered, the side that is clearly likelier than the other is enough.
- `beat-grid-v46`.

## Impact
- Specs: score-drafting
- Code: `app/slipping_beat.py`, `app/score_api.py`
