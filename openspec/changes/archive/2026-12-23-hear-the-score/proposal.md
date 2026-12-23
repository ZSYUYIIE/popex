## Why

The review plays the recording and its stems, bar by bar, but never what PopEx wrote. A musician has to read every note and imagine it to find the wrong ones, and cannot hear whether a correction is right. The only way to hear the draft is to download the MIDI file and open it in another program, where it runs in its own tempo and cannot be compared with the recording.

## What Changes

- The recording page and the notation can play the written notes, with the corrections, alone or on the right with the recording on the left.
- The written notes sound in the recording's own time, so switching between the two goes on from the same moment.
- A correction made while the written notes play is heard at once.

## Impact

- Specs: `score-review`.
- Code: new `app/score_audio.py`; `app/main.py` (`GET /api/jobs/{id}/score/saved/audio`), `app/static/app.js`, `app/static/score-notation.js`, `app/static/score-notation-audio.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`.
- No new dependency and nothing to download: the sound is made with numpy.
- Files: `playback/` beside the score, at most four, made again when missing.
