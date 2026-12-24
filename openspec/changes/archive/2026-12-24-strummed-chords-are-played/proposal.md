## Why

A strummed guitar or a hammered piano strikes the same few notes again and again, while the last ones still sound. That looks much like an echo, and the judge of `played-notes-v3` often takes it for one. In songs whose chords are struck in rhythm it keeps 79% of the played notes heard in a full mix, against 91% and 93% in piano arrangements and art songs. All 600 songs it learned from are of the second kind.

## What Changes

- The judge also learns from 400 songs whose chords are struck in rhythm, on guitars, pianos, organs and others. They count half, so that songs of the other kind do not lose by it.
- Its trees for the second look at a mix and an accompaniment stem are larger. The voice stem keeps its trees.
- The songs are shared out by number while training, so that the first look's chances always come from trees that know songs of every kind.
- `played-notes-v4` and `stem-notes-onset-v31`. Older scores say that a new draft hears more.

## Impact

- Affected specs: transcription
- Affected code: `app/models/played-notes-v4.json` instead of `v3`, `scripts/train_played_notes.py`, new `scripts/rhythmic_chords.py`, `app/score_pipeline.py`
- The songs come from POP909 (MIT) and the sounds from the same two MIT sound fonts as before. No new data or dependency.
