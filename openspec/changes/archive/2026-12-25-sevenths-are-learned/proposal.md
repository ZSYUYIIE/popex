## Why

The sevenths of chord symbols are named by thresholds that were set on synthetic tones. In 640 clips of songs with annotated chords they do no better than never writing a seventh: from a full mix they find 8% of those on major chords and 44% of those on minor chords, and half to five sixths of what they write is wrong. The triads, learned from such songs since Cycle 190, are right 92 to 98% of the time in pop, so the sevenths are now most of what is wrong in a lead sheet.

## What Changes

- Small decision trees learned from songs with known chords say whether a major or minor chord has a minor or a major seventh, from what the accompaniment plays, how often, what sounds and how common the tone is in the song.
- Every chord is judged twice, the second time knowing the same chord elsewhere in the song.
- Soft notes count, probable echoes and the melody do not.
- `audio-chords-v11`, `chord-sevenths-v1`, `score-pipeline-v56`. Older scores with chord symbols are marked `learned-sevenths`.

## Impact

- Affected specs: chord-symbols
- Affected code: new `app/chord_sevenths.py`, `app/models/chord-sevenths-v1.json` (0.3 MB) and `scripts/train_chord_sevenths.py`; `app/audio_chords.py`, `app/audio_chords_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`
- Trained on POP909 (MIT) with the two MIT sound fonts used before. No new dependency.
