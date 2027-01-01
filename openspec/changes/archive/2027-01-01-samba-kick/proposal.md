# Let the kick of a samba say where the beat is

## Why
In 5 of 10 made-up sambas every bar line lies beside the beat, and two are written at a quarter of their speed. The kick is on the beat and a sixteenth before it, and both sound alike to a beat tracker. Some bossa novas are followed at half their speed for the same reason.

## What Changes
- Of two close kicks in every beat, the later one is the beat.
- The same kick below 82 beats a minute is that of a bossa nova at twice the tempo.
- Snares between the beats do not move beats that such a kick is on.
- `beat-grid-v54`.

## Impact
- Specs: score-drafting
- Code: new `app/samba_kick.py`, `app/groove_bars.py`, `app/score_api.py`
