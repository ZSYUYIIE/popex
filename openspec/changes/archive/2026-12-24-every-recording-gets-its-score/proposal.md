## Why

A clip of five seconds got no score: "The draft score could not be saved safely". Its key signature had a confidence of 0.4997. Too little to write one, the score decided, and saved the confidence as 0.5, from which the check before saving concludes that there must be one. Any recording can land there, whatever its length.

A damaged file was answered with the words of a media tool ("[mp3 @ 0x561b48d089c0] Failed to read frame size"), and an all but empty one with "Tempo evidence is unavailable; score preview requires analysis tempo".

## What Changes

- The key signature is decided on the confidence that is saved.
- Damaged and empty files are answered in plain words that say what to do; what the media tool said goes to the log.

## Impact

- `app/tonal_context.py`, `app/media.py`, `app/score_api.py`; capabilities `score-drafting` and `recording-intake`. No version changes: scores that could be saved stay the same.
