# Design

- The longest bar becomes the song's time signature and the others are saved as shorter bars. The score format, the sheet and both exports already print a time signature for each of those, so no format changes.
- All cuts are weighed at once rather than each part by itself: where a part ends is only known from what follows it.
- The search runs on the beats that the groove settled, not on the tracked ones. On tracked beats a song followed in eighths has bars of other lengths.
- The grid is anchored on a bar in the middle. The first bar may start before the first beat, where its place is only estimated; anchored there, one of 23 songs had every bar line wrong.
- A mark forces a bar to start on its beat and is only used where the parts are found without it, so a mark in a song with one time signature works as before. Rejected: moving the other parts by as much as the marked one. Over 73 songs it gave 91% of the bar lines right, the mark alone 93.5%.
