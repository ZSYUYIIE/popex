# Room for corrections

## Why

A score held at most 2,000 corrections. Then a new one was refused with "This score has reached the correction limit.", without a way out. "Reset to prediction" was refused too, because a reset is itself an entry of the list, and what came before an earlier reset kept counting. Going through a long song note by note can reach that number.

Reading a score with many corrections was slow as well: every correction was compared with every note.

## What changes

- A score holds up to 10,000 corrections.
- A reset always works. What came before it is kept to undo it, and let go only when a later correction needs the room.
- The refusal at the limit says what to press.
- A correction finds its note by time. With 9,990 corrections the score is read in 0.23 seconds instead of 1.23.
