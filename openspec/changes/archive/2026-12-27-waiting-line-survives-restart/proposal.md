# The waiting line survives a restart

## Why

Recordings take turns, so with ten songs added most of them wait. The line was kept in memory only. When PopEx was stopped, every file that was not ready yet was marked as failed and had to be chosen again, although its copy was saved, and every draft that waited had to be started by hand.

## What changes

- A file that was saved but not ready is made ready after a restart.
- A draft that only waited waits again, in the order the recordings were added.
- What was at work when PopEx stopped does not start by itself, because it may be what made PopEx stop. It says so and goes on with one press, as before.
