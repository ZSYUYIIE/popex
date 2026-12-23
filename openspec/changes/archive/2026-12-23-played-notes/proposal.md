## Why

Without separated stems, half of the accompaniment in a draft is not played by anyone. On 110 whole songs with known notes, 94% of the melody and 97% of the bass notes are right, but 51% of the notes between them: a quarter are held notes heard as struck again when a drum or another chord comes in, a fifth are overtones, mostly of the bass. The musician has to delete some fifteen notes in every bar, and the piano roll, the MIDI file and the written notes played back are full of them.

## What Changes

- Small decision trees judge every note of the chords line: struck where it is, or an overtone or echo of another.
- A held note that is only heard again goes on as one note, as in the melody and the bass.
- Any other echo stays in the saved transcription, marked, and is left out of the score. The review notes say how many.
- Older scores of a full mix are flagged until drafted again.

## Impact

- Specs: `transcription`, `score-drafting`.
- Code: new `app/struck_notes.py`, `app/models/struck-notes-v1.json`, `scripts/train_struck_notes.py`; `app/note_model.py`, `app/score_api.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`.
- Versions: `stem-notes-onset-v12`, `score-pipeline-v39`. Schemas unchanged.
- Training data: the songs of the melody model (CC0 and MIT); nothing of them is shipped.
