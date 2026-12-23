## Why

Solo piano drafts can contain a drum part (issue #310). Of twelve classical piano pieces, five get drum hits, Haydn's Sonata 39/3 as many as 125. Of 120 piano and guitar arrangements of pop songs, 14 do. The drum detector learned from clips in which a chord part, a bass and a lead play together, never from one instrument playing a whole piece with loud low octaves and short chords. The false hits also decide how the bars are found.

## What Changes

- The detector is trained on 240 more generated clips of one piano, guitar or other struck instrument playing alone, without drums (`drum-voices-v2`).
- In a full mix, drums need less evidence than before, because the new detector mistakes far fewer notes for them. Quiet drums are heard more often.
- A second drum under a sure one needs evidence of its own.
- `stem-notes-onset-v10`. Older scores with drum hits are flagged `struck-notes`.

## Impact

`app/drum_voices.py`, `app/percussion_transcription.py`, `app/models/`, `app/transcription_pipeline.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, `scripts/train_drum_voices.py`, tests, `README.md`, `docs/drum-voices.md`, `THIRD_PARTY_NOTICES.md`. Capability: `transcription`.
