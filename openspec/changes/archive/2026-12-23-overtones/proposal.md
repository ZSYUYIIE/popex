## Why

In a full mix, the note model hears faint overtones as notes. In the accompaniment notation they stand alone on four or five ledger lines and pull the eye out of the staff (#342). On 14 popular songs with published sheets, none of 39 such notes is printed.

## What Changes

- The accompaniment reading reduction leaves out faint notes from C6 up that lie above the melody and over a sounding note at an overtone's distance, unless the song has strong notes that high.
- The score data and MIDI keep them, and a review note counts them.

## Impact

- Specs: `score-drafting`.
- Code: `app/score_construction.py`, `app/score_pipeline.py`.
- Saved scores are written without them at once; no version, schema or stored data changes.
