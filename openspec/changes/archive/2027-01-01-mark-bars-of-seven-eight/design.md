# Design

A bar's `beats` stays an integer for whole beats and is a float only when it ends in a half. Bar `n` still starts at position `n` times the meter; the half beat fills half of its place in the grid and the rest lasts no time.

Trackers treat a dropped eighth in three ways: they run on, lose the half in one interval, or spread the loss over several beats. The elapsed time from the start of the marked bar to four beats after it, in units of the usual beat around it, tells a lost half (-0.5), a gained half (+0.5) and neither (0) apart. Where the tracked beat at the bar line is more than 0.15 beats from the count, the bar is counted from its start and the next beats are laid evenly up to where the tracking settled. Beats the musician tapped are close to the count and stay as they are.

Triplets are refused in the half beat, which has no whole beat to divide in three.
