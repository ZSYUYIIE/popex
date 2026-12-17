# Proposal

## Why

Walking the complete workflow in a browser on main (5f8744c…212309a) gave a C-major song (chords C, Am, F, G; 19 F naturals and no F sharp among 330 transcribed notes) the key signature of G major. Every F in it then needs a natural sign. The tonal context ranked G Mixolydian (the notes of C major) above G Ionian, but a rule meant for songs that never sound the seventh degree promoted G Ionian. That rule treats the two readings as indistinguishable whenever their differing notes add up to under 6% of the histogram, even when one of those notes is clearly heard and the other not at all.

## What Changes

- Two same-tonic readings count as indistinguishable only when neither reading's own notes stand out: louder than every stray pitch class outside both readings and at least twice the other reading's own notes.
- When one side's notes are clearly heard and the other's are not, the better-scoring reading keeps its rank, and the key signature follows the notes actually heard.
- `modal-collections-v4`; `score-pipeline-v23` with the stale reason `key-signature-notes` for older scores with notes.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `score-drafting`: adds the requirement that the key signature follows the notes heard (an ADDED requirement within the existing capability).

## Impact

- `app/tonal_context.py` (the rule for indistinguishable readings, version), `app/score_pipeline.py` (version, stale reason), stale text in `app/main.py` and `app/static/app.js`, and the README.
- Saved scores keep validating; older scores with notes are flagged to draft again.
