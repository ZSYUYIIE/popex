## Context

`app/bar_path.py` finds the bars of music without drums from how strongly every beat looks like the start of a bar. The same small trees, trained on art songs from the Lieder corpus, tell the bar starts of pop songs as well as trees trained on pop songs do (area under the curve 0.94 against 0.95), although they never heard one.

## Decisions

- **One path, bars of four, now and then one of two.** A bar of two costs as much as the evidence of several bars, so it is only written when the music after it clearly speaks for the other bar lines.
- **The price is set on the safe side.** On 110 whole songs heard by PopEx, no song without a half bar gets one from a price of 10 on. At 11 the search finds 32 of the 99 half bars; 24 of the 32 lie within two bars of the true place and 11 exactly on it. That is enough to put most bar lines right, since every bar after the place is repaired.
- **Beat 1 is only moved when it is open.** Where the kick, the snare and the chord changes confirm a beat, it stays. Where they do not, the beat with the most evidence over the whole song is taken instead of a near tie, and the score still says that it is not confirmed.
- **The musician's word is final.** An empty list means that every bar is whole and is different from no list. A bar line they move takes the found bars along; it never makes the search write a new one to undo the move.
- **Only trustworthy songs are used to measure.** In 56 of 122 POP909 songs with half bars in their annotation, the same passage is annotated once from beat 1 and once from beat 3. Songs count here only when both published sets of bar lines agree, and when repeated passages start on the same beat.

## Rejected

- A model trained on POP909 for this: no better, and one more file to keep.
- Comparing repeated passages inside the search. A verse that returns a number of bars plus two beats later proves a half bar in between, but the bars found were nearly the same (0.86 and 0.88), for much more code.
