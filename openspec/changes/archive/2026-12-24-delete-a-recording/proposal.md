## Why

PopEx keeps a copy of every recording, its normalized audio, its stems when they are separated, and its scores: tens to hundreds of megabytes for one song, and private by the product's own rule. Nothing in the app deletes any of it. A musician who tried a wrong file, wants the space back, or does not want a recording kept has to find the folder and the database row themselves.

## What Changes

- "Delete this recording" stands at the end of each recording. It opens a sentence that says what goes and what stays, and a second press deletes.
- `DELETE /api/jobs/{job_id}` deletes the files, the database row and the corrections, all or nothing. It is refused while a step works on the recording or a file is in use.
- A removal that is cut short by a stop of the program is finished, or put back, at the next start.

## Impact

- Specs: `recording-intake` (added requirement).
- Code: `app/recording_removal.py` (new), `app/db.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`. One new endpoint, no schema change.
