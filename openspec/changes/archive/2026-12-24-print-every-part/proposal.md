## Why

The product's own acceptance scenario ends with rehearsing from the generated parts. To hand them out, a band leader had to choose a part, wait for the music, print, and start again for every player.

## What Changes

- "Print every part" lays out all parts for the bars shown and opens one print dialog. Each part starts on a page of its own under the title of the song and its own name.
- A part that is printed alone no longer has its name beside the first staff as well, which leaves more room for music.

## Impact

- `app/static/score-notation.js`, `app/static/score-notation.css`, `app/templates/score-notation.html`; capability `score-export`. The server is unchanged.
