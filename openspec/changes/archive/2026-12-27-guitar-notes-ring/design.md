# Design

- Every place of the hand kept its one cheapest shape, so there was nothing to choose from. It keeps the three cheapest on different strings now; with two the result is nearly the same, with five it is the same.
- What sounds on each string is carried along the best way to each state. That is not an exact search over all of them, which would be far larger.
- The cost was chosen among 0.75, 1.5, 3 and 6 on 60 songs: 3.8, 2.3, 1.4 and 0.9% of the notes cut another one off, and the hand moved 0.73, 0.75, 0.76 and 0.77 frets a note (0.72 before). With no cost the result is that of the version before.
- It takes 0.3 instead of 0.1 seconds for a song.
