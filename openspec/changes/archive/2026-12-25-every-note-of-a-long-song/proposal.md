## Why

A line of a score could hold at most 2400 notes and a whole score 5000. The test songs last little more than a minute, so nobody saw what that means for a whole song: measured by their density, the accompaniment loses notes in 5 to 9% of songs of 4.5 minutes and in 11 to 19% of songs of 5.5 minutes. In 24 minutes of music it kept 147 of 9566. With separated stems, a long song could hold more notes than a score took, and then had no score at all: 12 minutes of music ended with "The score could not be built".

## What Changes

- One place holds the limits, with room for half an hour of a dense song: 12000 notes in a line, 16000 heard in all lines, 20000 in a score with the musician's own, 12288 drum strikes.
- Where all lines together still hold more, the longest line gives up its faintest notes and a warning says how many, so that there always is a score.
- The notation page counts the notes of the bars it shows, not of the whole song, so a long song still opens.
- Scores with thousands of notes from before are out of date and say why; drafting again hears the recording anew and keeps corrections.

## Impact

- Affected specs: transcription, score-export
- Affected code: `app/score_limits.py`, the detectors, the score builder, the checks of saved files and `app/static/score-notation.js`
- Notes are heard as before, so shorter songs do not change. `stem-notes-onset-v32` only marks what was heard without the old limit.
