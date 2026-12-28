## Why

Whoever hears on the notation page that beat 1 is in the wrong place has a long way to mend it: leave the page, open the review, find **Bar lines** under **How the song is counted**, choose the beat, draft again, wait, and open the notation again. While the count plays, the page also follows the music, so the question about the count scrolls out of sight.

Song 346 of the local test set, whose bars start on beat 3: six steps over two pages. The setting itself is one number (`PUT .../score/bar-lines`), and the draft that follows needs to hear only the chords anew: 28 seconds for 4:22 minutes of music on a busy machine.

## What Changes

- After **Hear the count**, the notation page asks **What do you count where the higher click falls?** with the beats of the bar. Beat 1 settles it. Another beat moves the bar lines, drafts again and shows the new score.
- The question stays at the top of the window while it is open and says what is being done.
- **Something else is wrong** leads to the other choices about the count.

## Capabilities

### Modified Capabilities

- `score-review`: the count is mended where it is heard.

## Impact

The notation page's script, style and template, tests and docs. The existing endpoints are used. No stored data changes.
