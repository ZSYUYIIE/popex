# The tune repeats its notes

## Why

In 40 pop songs with all parts about equally loud, two thirds of the tune's notes are written in the melody. Most of the rest is not missing from the recording:

| Where the tune's other notes are | Equally loud | Tune in front |
| --- | --- | --- |
| In the accompaniment | 9.3% | 3.2% |
| Inside a longer note of the same pitch | 8.7% | 7.2% |
| Heard 50 to 150 ms off | 5.7% | 5.3% |
| Not heard at all | 4.4% | 0.5% |

A tune that sings two syllables on one pitch is written as one long note. The melody joins every repeat unless the note model hears the attack at 0.65 or more, a limit that was set so that vibrato does not break held notes. The bass had the same fault, and `bass_strikes` mended it by weighing every conceivable moment inside a held note.

## What changes

- The same weighing for the tune of a full mix, with trees of its own (`tune-strikes-v1`) and shorter windows, for a tune lies higher and moves faster.
- It replaces the fixed limit there, in both directions: a break that the trees do not believe is joined.
- `stem-notes-onset-v44`.

## Not in this change

- The voice stem, recordings of a single instrument, and the accompaniment keep their rules.
