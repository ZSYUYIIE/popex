# Design

## What is the same music

Two bars are, when they sound alike (0.8 of 1 or more) and when four bars in a row around them do, with both bars at the same place. The likeness is the one that matches the bars of two versions (`app/version_bars.py`): the pitches of the tune, of the bass and of all notes, without octaves. It is asked of the prediction with the earlier corrections. Both bars also have to be as long and to show the same chords.

Other limits, measured with the same 269 drafts:

| Limit | Wrong bars with an offer | Offered bars | Right |
| --- | --- | --- | --- |
| 0.7 | 69% | 27,608 | 75% |
| 0.8 | 62% | 18,667 | 82% |
| 0.85 | 56% | 14,466 | 86% |
| 0.9 | 48% | 10,527 | 88% |

A bar that is offered wrongly costs one tick, and one that is not offered has to be found. So 0.8 was taken, where four in five are right.

## When it is asked

The answer to a chord correction carries the bars. A second request copies the chords from the corrected bar, so the page cannot send others by mistake. Nothing is stored about the offer.

## One press, one undo

Operations made together carry the same `step` in the correction log (log schema 3; logs of schema 1 and 2 are read as before). Every operation keeps its own target and anchor, so each bar survives a new draft by itself.
