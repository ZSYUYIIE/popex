## Why

Many pop guitar parts are played with a capo: Cycle 74 added tunings, but a guitarist with a capo on fret 2 still gets tablature counted from the nut, so every fret number is wrong for how they play. The README lists capo as not modelled.

## What Changes

- The tablature choices gain a **Guitar capo** select (No capo, or frets 1 to 9).
- The capo is stored in the existing tablature request as an optional `capo` map. Only guitar takes one, and fret 0 is dropped, so a request without a capo is unchanged.
- Like a tuning, a capo is a score input, so choosing one marks the score out of date until it is rebuilt.
- With a capo on fret n:
  - each open string sounds n semitones higher;
  - frets count from the capo, as the player reads them;
  - n fewer frets are available;
  - the tablature summary names it ("…, capo 2");
  - validation and corrections use the same strings.
- In MusicXML, the TAB staff lines are tuned to the strings as the capo makes them sound, so the open string plus the fret is always the written pitch, and a "Capo n" marking tells the player where the capo goes.

## Capabilities

### Modified Capabilities

- `tablature`: adds the requirement "Guitar capo".

## Impact

`app/tablature.py`, `app/score_sources.py`, `app/score_pipeline.py`, `app/score_construction.py`, `app/main.py`, `app/static/app.js`. API: `PUT /api/jobs/{id}/score/tablature` accepts `capo`; `GET` reports each instrument's capo and highest capo fret.
