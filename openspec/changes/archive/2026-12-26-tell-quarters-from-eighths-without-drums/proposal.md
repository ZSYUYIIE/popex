## Why

A beat tracker likes about 115 beats a minute, so it counts many ballads twice as fast. With drums PopEx notices. Without them it hardly does: of the 40 pop songs of `scripts/measure_pop_songs.py`, drafted without their drummer, 19 were written at exactly twice their tempo and 6 more in 2/4 (#640). Every bar is then half a bar and every note has twice its value. Art songs show the same: of 359 songs in 4/4 read in eighths, 39% were counted right.

The cause is in `app/bar_path.py`. It chooses the length of the bar by adding up how much every pulse looks like the start of one, and leans towards bars of 2.2 seconds. Half a bar nearly always starts something as well, so bars of half the length win.

## What Changes

- Whether the tracked pulses are quarters or eighths is a question of its own, answered by small decision trees (`app/pulse_level.py`, 117 KB) from what falls on each sixteenth of the bar, how the harmony moves and how long the bar lasts.
- They are trained on POP909 (MIT) and the OpenScore Lieder Corpus (CC0) by `scripts/train_pulse_level.py`, half of the pop passages with plain made-up chords as people strum them, some without a tune. Each tempo counts about as often as it is played, so that the many ballads of POP909 do not slow down other songs.
- In doubt the tracked tempo stays.
- A song counted in eighths is written in 4/4. Nothing in the notes tells 2/4 from half a bar of 4/4.
- Scores of recordings without drums from before are offered a new draft where the tempo leaves the question open.
- `scripts/measure_pop_songs.py` can leave the drummer out (`--no-drums`).

## Impact

- Specs: `score-drafting` (Slow songs keep their own tempo)
- Code: `app/pulse_level.py`, `app/bar_path.py`, `app/metre_from_notes.py`, `app/groove_bars.py` (two helpers moved), `app/score_pipeline.py`, `app/beat_grid.py`
- `beat-grid-v24`, `score-pipeline-v62`. No change of schema. Raw events are not touched.
