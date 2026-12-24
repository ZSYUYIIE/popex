## Why

Chords are what most musicians read first, and they are named by a formula set by hand: how well the sound and the notes match the shape of a triad, and whether the bass is on its root. On 24 songs with a moving bass the root is right 82% of the time, against 91 to 98% elsewhere, because a C over G is named after its bass. Two attempts to mend the formula gained as much there as they lost elsewhere. The melody and bass lines it reads are far better now than when it was set.

## What Changes

- A small network, trained on 640 songs with known chords, gives every chord on every beat a chance, from the sound and from the three lines of notes. It joins the old comparison and does not replace it.
- The usual order of chords, counted in 718 annotated songs, tips the scale between two changes.
- The confidence of a chord is the chance that its root is right.
- Without transcribed notes everything stays as it was.

## Impact

- New `app/chord_chances.py`, `app/models/chord-chances-v1.json`, `scripts/train_chord_chances.py`; `app/audio_chords.py` (`audio-chords-v10`); capability `chord-symbols`. Older scores stay as they are until drafted again.
