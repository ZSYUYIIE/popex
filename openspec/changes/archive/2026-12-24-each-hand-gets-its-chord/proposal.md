## Why

The accompaniment is written on two staves split at middle C. Most chords of a guitar or a piano lie across it, so they are torn apart: one note alone in the treble, the rest high in the bass, each staff with rests of its own. In 84 drafts, one chord in six that fits in one hand is shared by two, and one in eighteen asks a hand to reach further than an octave. Printed piano parts give 16 to 19% of their notes to the other hand than a split at middle C does.

## What Changes

- Every moment gets a split of its own, found over the whole song: chords stay in one hand, no hand reaches further than an octave where the other can help, and the hands move little.
- Only the notation changes (MusicXML, the notation page, print). The saved score and MIDI stay. Scores drafted before show it at once.

## Impact

- Affected specs: score-export
- Affected code: new `app/two_hands.py`, `app/score_construction.py`, `scripts/check_two_hands.py`
- The weights were set on piano parts of the OpenScore Lieder Corpus (CC0). No new dependency.
