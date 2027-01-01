## Why
In music without drums a few bars whose accents fall against the bar move the bar lines by a beat and back again, although the beat was followed without a fault (issue 984). A Chopin mazurka had 41% of its bar lines right for that reason. No single correction repairs such bars.

## What Changes
- A bar with a beat too many or too few needs more evidence than before.
- How sure the bars are is still judged with the old, cheaper price, so a doubtful stretch keeps lowering it.
- `beat-grid-v59`: chords of scores without drums are heard again on the new bars when a song is drafted again.

## Impact
- Affected specs: score-drafting
- Affected code: `app/bar_path.py`
- Songs with drums do not change.
