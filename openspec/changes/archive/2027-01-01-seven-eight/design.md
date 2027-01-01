# Design
- The score keeps positions in quarters, with bars that may be shorter and end in the middle of a beat. That exists for songs whose parts have different time signatures, so a song in 7/8 is one whose bars all have 3.5 of 4 beats. Nothing in the saved format changes, and the exports already write 7/8 for such bars.
- The time signature that is shown comes from the bars when all but the first and the last share one shorter length.
- Limits: 0.37 to 0.67 alike after the real bar in 13 songs in 7/8, 0.10 at most in 22 in 7/4 and 5/4.
- Five or seven pulses faster than 200 a minute are eighths. The fastest 7/4 at hand is at 184 and the slowest 7/8 at 213.
- Rejected: a meter of seven eighths as its own grid, since every correction, export and drum pattern counts in quarters.
- Left for later: choosing 7/8 by hand, which needs a new option on the page.
