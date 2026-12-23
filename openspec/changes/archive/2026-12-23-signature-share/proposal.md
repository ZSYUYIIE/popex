## Why

Of 100 drafts of songs and pieces with known key signatures, 80 have the right one, 8 the wrong one and 12 none. Classical piano is worst: 4 of 12 right. The signature follows the best-ranked mode, so a misheard mode writes the wrong sharps: Chopin's Étude Op. 25 No. 1, in A flat major, is written with five sharps.

The notes themselves are clearer than the mode. On 1,222 public-domain songs, with notes left out and false ones added, the signature whose own seven notes hold most of the music is right for 85%, and for 97% of those where it says it is at least 90% sure.

## What Changes

- The signature that holds most of the heard notes leads when it is at least twice as likely as the best-ranked mode's.
- The best reading written with that signature then leads the suggestions. If another mode scored higher, its tonal centre counts as uncertain and no mode is named.
- `signatureConfidence` is the chance of the signature. When no signature holds three quarters of the notes, the music probably changes key and nothing is forced.
- `modal-collections-v5`, `score-pipeline-v34`. Older scores with notes are flagged `signature-share`.

## Impact

`app/tonal_context.py`, `app/score_pipeline.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `THIRD_PARTY_NOTICES.md`. Capability: `score-drafting`. The score schema is unchanged.
