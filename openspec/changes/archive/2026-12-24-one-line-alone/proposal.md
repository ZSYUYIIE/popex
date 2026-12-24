## Why

A tune that is hummed, sung or played alone was taken for a full mix and split into melody, lowest line and chords. Its notes ring into each other, so four in ten went to an accompaniment that nobody played, with chord symbols that were right a quarter of the time.

## What Changes

- A recording in which only one note at a time sounds is recognised and written as one line: a melody, or a bass with tablature when it is low.
- It gets no accompaniment and no chord symbols, and the review says why.

## Impact

- New `app/single_line.py`; `app/note_model.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v23`), `app/score_pipeline.py`; capabilities `transcription` and `chord-symbols`. Recordings with separated stems are not affected. Older scores stay as they are until drafted again.
