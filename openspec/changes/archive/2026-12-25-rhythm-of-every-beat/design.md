## Context

A beat can be divided in 1, 2, 4, 3 or 6. A finer division always fits the notes better, so the fit alone cannot decide.

## Decisions

- **A probability model, not a trained network.** For each beat and division: how far the notes are from their places (a normal distribution, with one stray note in fifty), and how often something starts on each place of such a beat. Empty places count against fine divisions, so nothing else has to hold them back.
- **All beats together.** The likeliest sequence of divisions is found by dynamic programming, with a preference for staying and for staying among twos or threes.
- **The line teaches the model.** Spread, lateness and shares of the divisions are estimated from the line in three rounds, starting from usual values.
- **Few numbers, from free data.** How often places are played was counted in 163 songs of the OpenScore Lieder corpus (CC0). The other numbers were set on the same songs with made-up human timing; changing them by a third hardly matters. The ASAP performances (CC BY-NC-SA) are only used to evaluate.

## Risks

- Real triplets are rare in pop. A line needs two beats in three, and twos are far more usual at the start.
- The document schema does not change: a line still records its finest unit and its number of triplet beats.
