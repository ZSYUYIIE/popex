# Design

- **No thread waits.** `DraftTracker.run` puts the recording in the line. If somebody is at work it returns, and otherwise it drafts until the line is empty. The same holds for uploaded files (`OneByOne`). There is no thread of its own to start, stop or lose, and a single draft runs as before.
- **Ready ones first.** The line is gone through from the front, and a recording whose audio is still prepared or downloaded is passed over, so a slow link holds nobody up.
- **Drafting again goes next.** Somebody who changes the tempo of a score looks at the page and waits. Reused steps make it short.
- **Links are still fetched on their own**, since they wait for the network. They already share one lock.
- **The line lives in memory**, like the progress of a draft.
