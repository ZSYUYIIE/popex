# The tune of a verse helps to find it in the next

## Why

From a full mix a good quarter of the tune is missing or stands in the chord line (#769). In 63 whole pop songs, tempo, bars, key, rhythm and chords are 96 to 100% right on average, and only 71% of the tune is found.

Each note is judged by its sound and by the notes around it. A song plays its verse and chorus more than once, and what is hidden in one is often plain in the next. PopEx does not use that.

## What changes

- PopEx looks for the passages of the recording that sound most alike. For every note that may be the tune it asks what stands at the same place there, and whether that looked like the tune.
- Small decision trees weigh the answers together with the chance the note had. They learn from whole songs that were loosened first, since the songs of the dataset repeat a phrase to the millisecond.
- The listener becomes `stem-notes-onset-v49`.

## Not part of this

- Chords: hearing the repeats together was tried for them and gave 0.1 to 0.4 points.
- Notes that were not heard are not added.
- Another version of the song is never asked.
