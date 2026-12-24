## Why

"Xiao ping guo" has a steady 125 beats a minute. The beat tracker, which knows only coarse tempos, locks onto 120, falls behind and jumps every few bars. Every bar line, length and chord of the draft is wrong, and choosing 125 by hand does not help, because the tracker slips again. In the drum hits of the whole song the tempo shows to a tenth of a percent.

## What Changes

- Where the drum hits fall far better on one steady grid than on the tracked beats, and kicks and snares lie on the beats of that grid, the beats of the grid are used.
- The same holds for a tempo the musician chose.
- A review note says so.

## Impact

- New `app/steady_drums.py`; `app/score_api.py`; capability `score-drafting`. The saved analysis stays as it is. Songs whose tempo moves, and all others that are tracked well, stay as they are.
