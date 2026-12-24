## Why

Many pop tunes hardly use the one or two notes that tell neighbouring key signatures apart. Of 64 pop songs measured for the first time, 4 were drafted without a key signature and 2 with a neighbouring one, though their chords leave little doubt: a song on F, G, A, C and D with B flat chords is in F.

The key signature came from the notes alone. The chords heard in the recording only helped to rank the modes.

## What Changes

- Among the signatures the notes leave open (at least 10% likely), the tones of the heard chords choose.
- Signatures the notes rule out stay ruled out, whatever the chords borrow.
- `modal-collections-v7`, `score-pipeline-v47`; older scores with chord symbols are marked with the reason `chord-signature`.

## Impact

- Affected specs: score-drafting
- Affected code: `app/tonal_context.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`
