## Why

The notation can show one part, but every sound it offers plays the whole band. A bass player who reads the bass line cannot hear only that line to check it, and cannot leave it out to play it. `docs/hear-the-score.md` lists this as a limit ("Every part sounds, also when the notation shows one of them"), and the README says the notation plays "not separate stems", although separated stems are on the disk.

## What Changes

- With one part shown, **Hear** also offers that part alone and the band without it, in the written notes and, when the part was written from a separated stem, in the recording. It also offers the recording on the left with that part's written notes on the right.
- `GET /api/jobs/{id}/score/saved/audio` accepts `part` and `hear=only|without`, and `sound=recording` together with them.
- `exportParts[].stem` names the stem a part can be heard in, or is null.

## Impact

- Affected specs: score-review
- Affected code: `app/score_audio.py`, `app/main.py`, `app/static/score-notation-audio.js`, `app/static/score-notation.js`, `app/templates/score-notation.html`
- The score, its corrections and the stems are only read. No new dependency.
