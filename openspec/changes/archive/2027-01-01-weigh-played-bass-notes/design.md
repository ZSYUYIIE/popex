# Design

The chance that a note is played comes from `app/played_notes.py` and is there already when the lines are chosen. Its log odds are added to those of the bass trees with a weight, and the line is more lenient. Weights from 0.6 to 1.3 and leniences from 1 to 2.6 were compared on 89 pieces; 0.8 and 1.5 gain in every style but metal, and nearly everywhere near them the result is the same.

The left hand of a piano is surely played as well. In five of 27 pop songs, whose bass holds long notes, it got into the bass line, and in one 68% of the written bass notes were right instead of 96%. So nothing is added while a note that the bass trees are sure of is held. The largest loss in a pop song is then 7 points.

More lenience without the chance was tried first. It trades wrong notes for found ones and gains next to nothing.

Training the bass trees again on other styles would need real bass lines of these styles with known notes, which are not at hand.
