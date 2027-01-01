## Why
Songs in 7/8 and 5/8 often have single bars of 4/4 or another length. Such a bar could not be marked: no lengths were offered, every bar of the song was listed as a shorter one, and the bars after the other bar stayed wrong (issue #1006).

## What Changes
- In a score in 5/8 or 7/8 a bar can be given any length from one beat to one quarter more than the others, in eighths.
- Drafting again keeps the side called right and moves the bars on the other side.
- The score is still named 7/8 or 5/8, and only the marked bars are listed and named in a review note.

## Impact
- Spec: score-drafting.
- Code: `app/odd_metres.py`, `app/score_api.py`, `app/short_bars.py`, `app/main.py`, `app/static/app.js`.
- `usualBeats` is new in the answer of `/score/short-bars` for such scores. Saved requests and scores keep their format.
