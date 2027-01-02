## Decisions
- It is a correction on the saved score, not a new draft: nothing is transcribed again, other corrections stay, and the prediction is untouched.
- The notes between the first and the last chosen one are examples too: what was not chosen there is not the tune. A phrase therefore needs four notes of each kind.
- A small regression on tone and height, trained on the phrase alone, is added to the log odds of the existing trees. The regression alone found much less.
- The drafted melody counts as far as it was right in the phrase. Without that, melodies that were already right lost five points on average.
- PopEx's moves are stored with `found`, so that a second phrase may change them while the musician's own stay.
- Only drafts of the whole mix: with stems the melody is the voice.

## Measured
1,016 tries on 425 kept drafts of made-up songs, F-measure outside the phrase: below 20 goes from 9 to 54, 20 to 40 from 31 to 57, 40 to 60 from 52 to 61, 60 to 80 from 73 to 74, above 80 it stays at 90.
