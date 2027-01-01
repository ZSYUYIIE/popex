## Why
In music without drums the first followed beat can lie a few hundredths of a second before the recording. When the musician moves the bar lines so that a bar starts there, every followed beat is thrown away and the score falls back to one even tempo (issue 989).

## What Changes
- A beat before the recording is left out wherever it lies in its bar, and the others stay as followed.
- `beat-grid-v62`.

## Impact
- Affected specs: score-drafting
- Affected code: `app/bar_path.py`
- Scores that keep their followed beats today do not change.
