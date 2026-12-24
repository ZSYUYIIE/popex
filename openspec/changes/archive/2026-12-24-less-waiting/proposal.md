## Why

Drafting a real song of 2:13 took 40.6 seconds on a busy four-core machine, 8.3 of them for the step that names parts and voices. That step hears nothing: most of its time went into writing its result as indented JSON, which Python encodes many times slower, four times over, and into checking the same bytes again at every later step.

## What Changes

- The interpretation draft and the raw transcription are written as compact JSON.
- A draft whose exact bytes were checked in this process is not checked again. Any other bytes are, as before.

## Impact

- Affected code: `app/transcription_draft.py`, `app/transcription_events.py`
- The same song takes 32.3 seconds, and its score is the same. Files saved before stay readable.
