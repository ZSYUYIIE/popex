## Why

A tablet is what stands on a music stand, and there the notation page began with its controls. On a tablet of 820 by 1180 pixels the first staff came 565 pixels down, almost half of the page; held sideways (1180 by 820) one part began at 487 pixels, and one line of music was in view. A laptop needs 369. Choices, buttons and the question about the count each took lines of their own next to empty space.

There was also a way to lose the choices. A device that opened the page narrow has them folded. Turned wide, the line that opens them was hidden, and part, size and version could not be reached until the page was loaded again.

## What Changes

- Below 1180 pixels the page folds part, size, version and bars into the line that names them, as it does on a phone.
- Between 1180 and 1279 pixels they stay on one line.
- The hint, the buttons beside it and the question about the count share their lines instead of wrapping.
- When a device is turned, the choices fold or unfold with the room there is.
- The hint says "Tap" where a finger points.

## Capabilities

### Modified Capabilities

- `score-export`: the notation page opens with the music on a tablet too.

## Impact

`app/static/score-notation.css`, `app/static/score-notation.js`, one span in `app/templates/score-notation.html`, tests, docs. No endpoint, schema, dependency or score changes.
