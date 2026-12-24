## Why

From separated stems 10% of the accompaniment's notes are missing in famous pop songs and 4% of the written ones are wrong. More than half of the missing notes are played octaves taken for overtones, or notes struck again soon. Nearly all wrong ones are octaves. For a full mix a better judge has settled this since `played-notes-v1`. A stem is still judged by the old one, and its soft notes are never listened for.

## What Changes

- The notes of an accompaniment stem are judged by their partials and by a second look, like those of a full mix, with trees of their own (600 songs, most of them with a little of the other instruments in the stem).
- The stem is heard a second time with a lower limit, and soft notes that are probably played join it. They carry the mark of soft notes, so beat, bars, chords and key are told without them.
- `struck-notes-v2`, the old judge, and its training script go.

## Impact

- `app/played_notes.py`, `app/note_model.py`, `app/struck_notes.py`, `app/models/played-notes-v2.json`, `scripts/train_played_notes.py`; `stem-notes-onset-v29`; capability `transcription`. Full mixes are heard as before.
