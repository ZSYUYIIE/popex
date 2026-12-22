## Why

The defining workflow continues from separated stems to transcription and the score, but the manual real-model workflow stopped after separation and stem downloads. Drafting from stems was covered only by tests with synthetic stem notes, never with real Demucs output. The workflow had also not run since 2026-11-26, and its documentation still described it as blocked before dispatch.

## What Changes

- After the existing separation checks, the validator re-runs the real audio analysis on the same job and starts **Draft the score**. It then requires:
  - completed transcription and score, with no second inference;
  - every note on a separated stem line;
  - non-empty MusicXML and MIDI downloads.
- The safe summary gains `draftStatus` and `draftLines`, and the workflow check requires both.
- The documentation records the real runs on main `d505e56` and on this branch.

This is validation tooling only, with no product behaviour change, so `skip_specs: true`.

## Impact

`scripts/validate_demucs_linux_real_model_e2e.py`, `.github/workflows/demucs-linux-real-model-e2e.yml`, `tests/test_demucs_linux_real_model_e2e.py`, `docs/runtime/demucs-linux-real-model-e2e.md`, `README.md`.
