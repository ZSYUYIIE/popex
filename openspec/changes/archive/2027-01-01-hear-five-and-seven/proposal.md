# Hear five and seven beats per bar

## Why
Songs with drums in 5/4 and 7/4, common in fusion and progressive metal, are always written in 4/4 or 3/4 unless the musician chooses the time signature (issue 937). Of 200 such test songs none was heard.

## What Changes
- A song with drums that clearly repeats every five or seven beats is written in 5/4 or 7/4.
- A slow one whose eighths were tracked as beats is written at half the tracked tempo.
- In 5/4 and 7/4, heard or chosen, bars start where the harmony changes, and beats tracked halfway between are moved.
- `beat-grid-v41`.

## Impact
- Specs: score-drafting
- Code: `app/odd_metres.py` (new), `app/beat_grid.py`, `app/score_api.py`
