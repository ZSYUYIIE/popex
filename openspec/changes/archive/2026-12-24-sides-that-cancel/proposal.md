## Why

A stereo recording with one side upside down (a cable wired backwards, some microphones and converters) gets no score. Every step listens to both sides together, and together they are silent: "Analysis audio is silent or too quiet to analyze reliably." It sounds normal on headphones, so the musician cannot tell why. All four songs tried this way failed.

## What Changes

- When the two sides of a stereo recording cancel each other, PopEx turns one around in its working copy. The uploaded file is not changed.

## Impact

- `app/media.py`; capability `recording-intake`. No version changes: recordings that already gave a score keep it.
