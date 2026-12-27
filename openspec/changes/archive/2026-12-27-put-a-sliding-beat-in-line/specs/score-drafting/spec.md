## ADDED Requirements

### Requirement: A beat that slides is put in line
Where the tracked beats of a song with drums run evenly, slide by about half a beat, and run on evenly at the same tempo, the score SHALL offer the song each side of the slide as its beat and SHALL follow the one that the kicks, snares, bass and chords fit clearly best. The review notes SHALL say so. Without a clearly better side the tracked beats SHALL stay. The saved analysis SHALL NOT change.

#### Scenario: Half a beat to the side
- **WHEN** the tracked beat of a song slides between the beats after a syncopated passage and stays there
- **THEN** the bars after the slide begin on the same beat of the music as those before it, and a review note says that the beat slid

#### Scenario: A tempo that moves
- **WHEN** a song slows down, speeds up or changes its tempo
- **THEN** the tracked beats stay

#### Scenario: A beat the musician tapped or set
- **WHEN** the musician tapped the beats or set the tempo
- **THEN** the beats are not moved
