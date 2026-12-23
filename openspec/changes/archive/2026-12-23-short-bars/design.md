## Context

A position in a score is a number of quarter-note beats from the start, and about twenty places (exports, engraving, corrections, chord mapping, validation, the page) rely on "bar `n` starts at beat `n * meter`".

## Decisions

- **Positions keep that rule.** A short bar takes the same room as the others and its last beats are missing: nothing starts there, they last no time and no length counts them. The alternative, running beat numbers with a table of bar starts, would change the meaning of every saved position and every correction.
- **One module knows about missing beats.** `app/short_bars.py` turns positions into lengths and lengths into positions. The beat grid keeps the missing beats a millionth of a second before the next bar line, so times keep rising and the two maps stay simple.
- **Only a short bar says so.** A measure has a `beats` field only when it is shorter, so a score without short bars has the same content as before.
- **The choice is a moment, not a bar number**, like the bar lines the musician sets: it survives another tempo or a new version of the beat grid.
- **The musician says which side is right.** Bars can be off after the short bar or before it. The first version of this change let the drums and chords decide again with the missing beats counted in. On whole songs with two or three short bars that flipped the bar start while only some were marked: one song fell from 58% to 21% of its bar lines right after the first correct mark. Someone who works through a song needs the side they call right to stay where it is, so the mark itself is the bar line everything is counted from.
- **Marks go along with moved bar lines.** The marked bar is the first one that starts at the mark or after it.
- **Shorter bars only.** An extra half bar is written as a bar of 2/4, which is how these songs are printed.

## Risks

- A wrong mark moves the bars on one side of it. It is listed with its bar and time, and removing it restores the score.
- Bars of 6/8 and 12/8 cannot be shortened: their beats are not the quarter notes the grid counts.
