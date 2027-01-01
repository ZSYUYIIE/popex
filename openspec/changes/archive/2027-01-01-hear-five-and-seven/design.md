# Design

Kick, snare, other hits, bass onsets and notes by pitch class are counted in sixteenths of the tracked beats. Each voice, less its mean at each sixteenth, is correlated with itself some beats later, and the voices are averaged. A metre scores the mean after one and two bars.

- Rejected: adding 5 and 7 to the accent contrast of `infer_meter`. The kick also plays inside such bars, so no beat stands out.
- Replaying copied note events instead of drafting the sound showed too good results, so the thresholds come from drafts of the sound: 0.1 for the likeness, 0.05 for the lead. Songs in three and four had no lead at all for five or seven.
- Beat 1 by harmony alone is right in 48 of 54 songs, with a tenth of the learned odds of a bar start in 53. Weights of 0.05 and 0.2 give the same.
- Moving beats by harmony alone moved three guitar songs wrongly. The snare separates all cases: 88% or more of its hits lie between where the beats are wrong, and under 20% where they are right.
- Detection runs in `score_timing`, so bars and chords share it. A chosen time signature always wins.
