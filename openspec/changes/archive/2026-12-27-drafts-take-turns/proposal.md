# Recordings take turns

## Why

Every recording that was added was made ready and drafted at once, whatever else was going on. Measured on four cores with four songs of four minutes:

| | all at once | one after another |
| --- | --- | --- |
| all four scores | 216 s | 149 s |
| the first score | 202 s | 46 s |
| memory | 2.8 GB | 1.2 GB |

A song of 24 minutes needs about 5 GB, so two of them could end PopEx on a computer with 8 GB. And each waiting draft held one of the 40 threads of the server: from the 41st recording on, the page got no answer any more.

## What changes

- One recording is drafted at a time, and one uploaded file is made ready beside it. Those that wait hold no thread.
- The first in the line whose audio is ready goes next. A recording that already has a score goes before those without one.
- A waiting recording says "Waiting for its turn" and how many come before it, shows no steps and no progress, and can be deleted.
