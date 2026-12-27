# Half bars are found without drums

## Why

Many pop songs have one bar of two beats, often just before a chorus. PopEx looks for such bars only in songs with drums. Without drums a bar can only be whole, or one tracked beat longer or shorter. An acoustic version of such a song is therefore half a bar off from that place to the end (#763).

Whole songs from POP909 without drums, played with sampled instruments and drafted from the audio: of 44 songs with half a bar inside, 67% of the bar lines were right, and one song was right throughout.

## What changes

- In 4/4 without drums, a bar may have two beats where the music after it starts its bars two beats sooner.
- Music that comes again is a second witness: a verse or chorus that is played again has its bar lines at the same places (`app/repeats.py`).
- Such a bar is listed and named in a review note like one found with drums, and the musician can move or remove it.
- Older scores in 4/4 without drums are flagged.

## Not part of this

- Songs with drums. There the repeats were tried on 41 recordings and changed nothing for the better.
- Shorter bars in 3/4, 6/8 and 12/8, and under beats the musician tapped.
