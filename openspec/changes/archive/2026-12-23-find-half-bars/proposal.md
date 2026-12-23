## Why

About one pop song in five has a single bar of 2/4 among bars of 4/4. Since the last change the musician can mark it, but first has to notice that the bars are off, find the place and say which side is right. On 66 whole songs with such bars, 74% of the drafted bar lines were right, and one song in three was right from start to end (#312).

## What Changes

- In a song in 4/4 with a tracked beat and drums, PopEx looks for bars of two beats itself and writes them.
- The same evidence chooses the beat that starts the bars where the drums and chord changes leave it open.
- A half-time groove, with the kick on 1 and the snare on 3, starts its bars on the kick. The backbeat rule put them a beat off.
- A review note names each one, says that the place can be a bar or two off, and says where to change it. The control lists them as found in the recording; removing one keeps the others, and "Detect again" looks for them anew.
- What the musician decided comes first: with their own list nothing is searched, and moving the bar lines moves the found bars along.

## Impact

`app/half_bars.py` (new), `app/bar_path.py`, `app/beat_grid.py` (`beat-grid-v12`), `app/score_api.py`, `app/score_sources.py`, `app/main.py`, `app/static/app.js`, tests, `README.md`, `docs/beat-grid.md`. New endpoint `DELETE /api/jobs/{id}/score/short-bars`; `shortBarChoice` gains `set`. No new model, dependency or schema. Capability: `score-drafting`.
