## Why

A real recording of little more than two minutes has over 500 doubtful notes. Nobody goes through that many one by one, so a musician who wants a clean sheet has to live with them or delete them bar by bar.

Measured on 40 songs from a full mix, 85% of the written accompaniment notes are right. Without the doubtful ones it is 96%, while the share of the played notes that are written falls from 76% to 65%. Which of the two is better depends on what the sheet is for, so it is the musician's choice.

## What Changes

- "Leave out the doubtful notes" takes all notes that are still doubtful out of the score with one press. What was confirmed or changed before stays.
- It is one correction (`leave_out_doubtful`), so one "Undo" brings them all back, and it is applied anew when the song is drafted again.

## Impact

- Affected specs: score-review
- Affected code: `app/score_corrections.py`, `app/static/app.js`
