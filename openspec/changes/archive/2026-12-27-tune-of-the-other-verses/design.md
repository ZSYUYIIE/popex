# Design

## By the clock

The tune is chosen before the beats are known. So passages are compared by the clock, in tenths of a second, over five seconds. In those a repeat played one percent faster has moved by a twentieth of a second at most. Comparing by the published beats was not better.

What is compared: the pitch classes of all notes that may be the tune, and the pitches of those that look like it, each half. The table of all pairs of moments would need gigabytes for a long recording, so the best place is kept for each second of distance only.

## A third look

`melody-line-v6` stays as it is and gives each note its chance. `tune-repeats-v1` sees that chance, the likeliest other note struck with it, and for up to four repeats: the chance of the same pitch at the same place, the chance of another pitch there, whether the pitch is heard there at all, and how alike the passages are. A song without repeats has none of these signs.

## Songs that people play

More than three quarters of the songs of POP909 repeat their phrases to the millisecond. A model that learns from them expects a note exactly where it was, and a test on them flatters it. So for training and for the test every song has a tempo that drifts by up to 2%, notes that lie up to 35 ms (the tune) or 15 ms (the band) beside their place, as a standard deviation, and up to 8% of the notes of the tune left out or changed.
