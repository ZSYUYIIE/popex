# Design

The trees of `deep-bass-v1` weigh harmonics relative to the note, so they hold an octave higher without new training. At a chance of 50% they double the bass notes found in metal. In pop songs, whose bass is heard well, the same step adds wrong notes (right notes fell from 73 to 58%).

So the song is judged first. A place counts as hidden when its chance is above 50%, the note model did not hear the note itself and the bass line has nothing there or only an overtone. As a share of the line such places are 0.36 to 1.7 in 13 of 14 made-up metal pieces and 0.25 at most in 27 pop songs; from 0.3 on the bass is hidden. Once that is known, a chance of 35% is enough.

Four of the metal pieces were not looked at before the limits were set. They gained as much.

Only a full mix is treated this way. A bass stem has no guitars.
