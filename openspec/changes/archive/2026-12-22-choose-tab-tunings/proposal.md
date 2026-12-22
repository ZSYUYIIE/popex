## Why

The MVP promises guitar and bass tablature for intermediate musicians, but on main every tab is fingered in standard tuning. Many players use something else: Drop D, a half step down, or a five-string bass. For them the suggested frets are wrong or missing. A Drop D riff on the low D shows as "outside the guitar range", and a five-string bass line's low B and C have no position at all (the synthetic test bass line's C1 is reported `out_of_range`). The README's Known limitations lists "alternate tunings ... are not modelled".

## What Changes

- The tablature choices panel gains a **tuning** select per instrument:
  - bass: Standard 4-string, 5-string (B E A D G), Drop D, Half step down;
  - guitar: Standard, Drop D, Half step down, Whole step down, DADGAD, Open G.
  PopEx does not detect tunings; the musician chooses the one the player uses.
- The choice is stored with the existing tablature request as an optional `tunings` map that keeps only non-standard tunings. A standard-tuning request, and every score saved before this change, is byte-for-byte the same request and fingerprint. A non-standard tuning is a score input, so the saved score is marked out of date until it is rebuilt.
- Fingering, the saved score's tablature summary (tuning name, open strings), its validation, string and fret corrections, re-fingering after a pitch correction, and the MusicXML TAB staff (`staff-lines`, `staff-tuning`) all use the chosen tuning. The score warnings name it.

## Capabilities

### Modified Capabilities

- `tablature`: MODIFIES "Bass tablature by default" (standard tuning unless the musician chooses another), and ADDS "Chosen tuning".

## Impact

- `app/tablature.py`, `app/score_sources.py`, `app/score_pipeline.py`, `app/score_construction.py`, `app/score_artifacts.py`, `app/score_corrections.py`, `app/main.py`, `app/static/app.js`.
- API: `PUT /api/jobs/{id}/score/tablature` accepts optional `tunings`; `GET` lists each instrument's tunings and current tuning.
- Score schema unchanged (the tuning lives in the existing `tablature.request`).
