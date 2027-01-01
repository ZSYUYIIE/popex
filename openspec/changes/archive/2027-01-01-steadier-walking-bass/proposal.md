# Know swing also when it is mastered loud

## Why

Swing that is mastered 6 dB louder can lose a third of its tune (issue #933), because its bass no longer passes for a walking one.

## What Changes

- A walking bass needs 45% of its steps to be one or two beats long, 55% before.

## Impact

- Spec: transcription
- Code: `app/bass_line.py`, `app/transcription_pipeline.py` (`stem-notes-onset-v63`)
