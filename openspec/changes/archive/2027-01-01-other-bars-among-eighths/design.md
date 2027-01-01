## Decisions
- The bars of these songs are already laid out one by one in eighths, so a marked bar is placed there (`bars_around`), counted in both directions from the bar line called right. Each mark belongs to the nearest place where a bar starts, or ends before that bar line.
- The longest bar stays the length of the grid, so a bar of 9/8 makes it five beats. That is hidden: the time signature shown is the one that more than half of the bars have, if it ends in the middle of a beat.
- Bars up to one quarter longer are offered. Anything longer can be written as two bars.
- PopEx does not look for such bars by itself.

## Measured
16 made-up songs in 7/8 (metal, prog, riffs) were drafted, one bar was marked in the first third with the bars before it right, and one in the second half with the bars after it right, with 1.5, 2, 2.5, 4 and 4.5 beats: 160 drafts. In 15 songs every bar line on both sides is where it should be. In the other one, one or two bar lines near the start are more than 0.07 s off, where the beat was followed unevenly.
