# Links find their runtime and say what went wrong

## Why

- YouTube links need a program that runs the site's scripts. The README and the Windows check ask for Node.js, but yt-dlp starts only Deno unless it is told otherwise, and PopEx did not tell it. A computer with Node.js 22 ran without any (`{'deno': None}`), which yt-dlp calls deprecated, "and some formats may be missing".
- PopEx asked for exactly the yt-dlp of 4 July 2026. Six newer ones are out by 26 December. Sites change, and an old yt-dlp is a usual reason for links that fail.
- A recording over the length limit and a live stream both ended as "Extraction completed but no source audio file was produced". yt-dlp skips what is filtered without an error, and the reason was lost.
- Other errors were shown in the words of a command line: "Use --cookies-from-browser or --cookies for the authentication. See https:/<local media>".
- Nothing of this was covered by a test.

## What changes

- Node.js and Deno are both used. `popex[links]` and the Docker image bring Deno along.
- Any yt-dlp from 2026.7.4 on is accepted. New installations get the newest that runs on their Python.
- A link that fails says why in a sentence a musician can act on. The words and the version of yt-dlp are under "Technical details".
