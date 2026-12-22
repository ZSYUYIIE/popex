## Why

The most common way a pitch tracker goes wrong is an octave error: a bass note heard as its second harmonic, or a vocal line catching a note from another instrument. On main nothing tells the musician which notes are implausible for the instrument their line comes from. A bass-stem note at E5, above the top of a 24-fret bass, appears just like any other note, and the musician has to spot it by ear. The README's next planned cycle names "instrument range checks on the reduced vocal and bass lines".

## What Changes

- Notes on the vocal line (vocal stem) are checked against a singer's usual range, E2 to C6. Notes on the bass line (bass stem or the full mix's lowest line) are checked against a bass guitar's, B0 to G4.
- A note outside its range is flagged in the measure review ("above the usual bass range (G4)"). Where moving it by whole octaves lands inside the range and within a fifth of the median of up to four in-range neighbours on each side of the same line, that octave is offered: "try E2" while reviewing, a **Use E2** button while editing. The button applies the existing pitch correction, so undo works as usual.
- The score panel shows an **Instrument ranges** summary per line, and a review warning per line with notes outside.
- The check is derived from the score being shown, corrections included, every time it is served. It never moves a note, and it changes no saved score, schema or prediction.

## Capabilities

### Modified Capabilities

- `score-review`: adds the requirement "Instrument range checks".

## Impact

- `app/instrument_ranges.py` (new), `app/main.py` (saved-score payload adds `rangeChecks` and warnings), `app/static/app.js`.
- API: `GET /api/jobs/{id}/score/saved` gains `rangeChecks`; per-note flags only when `includeMeasures=true`.
