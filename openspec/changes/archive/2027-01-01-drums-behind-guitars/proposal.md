# Tell drums behind loud guitars from the guitars

## Why
Dense metal can lose its whole drum part, and distorted guitars without a drummer can get one (issue 949).

## What Changes
- A part that only the usual detector hears is judged by its clear snares and toms as well as by its sure hits.
- `stem-notes-onset-v65`.

## Impact
- Specs: transcription
- Code: `app/percussion_transcription.py`
