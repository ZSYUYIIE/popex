## Why

Every note is placed by the bar lines, and a musician can set the tempo, the time signature, the bar lines and shorter bars. But whether the bars are right has to be judged by watching the bar number change while counting along. A count over the recording makes a wrong beat 1 heard at once.

Playback also squeezed the first bar of a recording that opens inside it.

## What Changes

- "Recording with a count" on the recording page and in the notation: a click on every beat of the score, higher on beat 1.
- Beats of a first bar that the recording cuts off keep their length, in the count and in the written notes.

## Impact

- Specs: `score-review`.
- Code: `app/score_audio.py` (`score-audio-v2`), `app/main.py` (`sound=count`), `app/static/app.js`, `app/static/score-notation-audio.js`, `app/templates/score-notation.html`.
