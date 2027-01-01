# Leave out a bar that is over before the recording starts

## Why
A rendered pop song in 12/8 gets no score at all. It has bars of two beats, so each bar of four is written as two bars of 6/8. The first bar begins before the recording, and its first half is over before the recording starts. Both its bar lines would be written at 0, and a bar without a length stops the score.

## What Changes
- Bars of 6/8 that are over before the recording starts are left out.
- `beat-grid-v53`.

## Impact
- Specs: score-drafting
- Code: `app/beats_in_threes.py`
