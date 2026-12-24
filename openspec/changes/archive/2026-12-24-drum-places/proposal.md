## Why

The draft of a real country song (Karissa Hobbs, *Let's Go Fishin'*, CC BY 3.0) says that 785 of its 1,110 drum hits "had no clear place in the rhythm". On the bars of the score they fit well: 89 stand noticeably off. The number comes from an earlier step that places events on beats of its own, here at 118 per minute, where the score rightly counts 89.

In 57 of 127 measured drafts with drums, the message was about more than a tenth of the hits, while 3 to 5% stood off the beat. A musician who reads it looks for faults that are not there.

## What Changes

- A score whose bars follow the recording judges its drum hits by its own bars only: the message about hits written noticeably earlier or later than played stays, the other one goes.
- Saved scores stop showing the false message without being drafted again.

## Impact

- Affected specs: score-drafting
- Affected code: `app/score_construction.py`, `app/main.py`
- Drum notation does not change. The interpretation keeps its own placements.
