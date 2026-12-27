# Put a sliding beat in line

## Why

With real drummers, 4 of 40 measured pop songs lose most of their bar lines because of one slip (Cycle 329). Under syncopated drums the beat tracker leaves the beat, wanders for a few beats and goes on halfway between the beats at the right tempo. Every bar after that is half a beat off, and so are its rhythms and chords.

`app/steady_drums.py` mends beats only when all hits lie sharply on one steady grid. Real drummers do not play that sharply: their hits reach 0.64 to 0.80 of the 0.85 it asks for.

## What changes

- A slip is read from the beats alone (`app/slipping_beat.py`): eight even beats, at most six that wander, eight even beats at the same tempo, and the two lines miss each other by 0.4 to 0.5 of a beat.
- Each side is offered as the beat of the whole song. The trees that find the bars of songs with drums (`groove-bars-v1`) judge every even stretch by itself and say which side the music fits best.
- The review notes say when a beat was put in line.

## Not in this change

Songs with a beat the musician set or tapped, songs in 6/8 or 12/8 by choice, and music without drums. Slow songs counted twice as fast.
