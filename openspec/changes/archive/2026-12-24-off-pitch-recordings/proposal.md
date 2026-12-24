## Why

Many recordings do not lie at A = 440 Hz: tape speed, guitars tuned by ear, uploads that were sped up. The note model listens at standard pitch. Four pop arrangements moved by 35 cents lost a third to two thirds of their accompaniment score (74 to 52 and 28 of 100), and halfway between two semitones nearly all of it (9), with a wrong key and wrong chords. All songs measured so far were in tune, so this went unseen.

The analysis already estimated a tuning, but only its own chroma used it.

## What Changes

- The tuning of the whole recording is measured. From 8 cents on, the audio is moved to standard pitch before notes are heard, in the full mix and in stems, and the times are turned back.
- Chords use the same tuning, so both name their pitches alike.
- From 15 cents on, the review notes tell the musician how far to retune.
- The written notes sound in the tuning of the recording.
- `stem-notes-onset-v18`, `audio-chords-v9`, `score-audio-v3`.

## Impact

- Affected specs: transcription, score-review
- Affected code: new `app/recording_tuning.py`; `app/note_model.py`, `app/transcription_pipeline.py`, `app/audio_chords.py`, `app/audio_chords_pipeline.py`, `app/score_pipeline.py`, `app/score_audio.py`, `app/static/app.js`
- Recordings within 8 cents of standard tuning are heard exactly as before. No new dependency.
