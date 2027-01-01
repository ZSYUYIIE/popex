## Why
A chord typed as `B♭7` stayed at concert pitch in a part for a transposing instrument, while `Bb7` moved (issue #1010).

## What Changes
- Printed flats and sharps in a typed chord are stored as those of a keyboard. Saved corrections are read the same way.

## Impact
- Spec: chord-symbols.
- Code: `app/score_corrections.py`.
