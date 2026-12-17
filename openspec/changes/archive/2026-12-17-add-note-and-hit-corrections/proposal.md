# Proposal

## Why

The defining workflow ends with "correct the generated transcription", but a musician can only change or delete what the draft predicted. Missing notes and missing drum hits are among the most common transcription errors (the README lists "Corrections cannot yet add notes or hits" as a known limitation), so the musician has to finish those bars in notation software instead of in PopEx. The browser walkthrough confirms that every other correction works end to end (chord, undo, notation, exports).

## What Changes

- New correction `add_note`: a bar, a beat (quarter-beat steps), a length (quarter-beat steps), a pitch, and the score line it belongs to (one of the lines the score already has).
  - The added note gets a stable ID derived from the correction, so later corrections (pitch, timing, delete) can target it.
  - On a tablature line it is fingered like any other note.
- New correction `add_hit`: a bar, a beat (half-beat steps) and a drum voice, for scores that have a drum part.
- Added notes and hits are marked as added by the musician. They appear in the corrected view and every corrected download, never in the original view or the saved prediction, and undo, redo and reset cover them like other corrections.
- The edit mode of the measure table gains an **Add note** and an **Add drum hit** control per bar.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `score-review`: corrections can add notes and drum hits, kept separate from predictions.

## Impact

- `app/score_corrections.py` (two operations), `app/main.py` (review report), `app/static/app.js` and `styles.css` (controls), README limitation and status.
- No change to saved score files or their schema; the correction log stays at schema 1, which gains two operation kinds that older code reports as unsupported.
