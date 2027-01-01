## MODIFIED Requirements

### Requirement: A beat that slides is put in line
Where the tracked beats of a song with drums run evenly, slide by about half a beat, and run on evenly at the same tempo, the score SHALL follow the side of the slide that the kicks, snares, bass and chords fit clearly best. Where the tracker wandered for some beats, a side that is clearly likelier than the other SHALL be enough. The review notes SHALL say so. Without a clearly better side the tracked beats SHALL stay. The saved analysis SHALL NOT change.

#### Scenario: Half a beat to the side
- **WHEN** the tracked beat of a song slides between the beats after a syncopated passage and stays there
- **THEN** the bars after the slide begin on the same beat of the music as those before it, and a review note says that the beat slid

#### Scenario: A tempo that moves
- **WHEN** a song slows down, speeds up or changes its tempo
- **THEN** the tracked beats stay

#### Scenario: A beat the musician tapped or set
- **WHEN** the musician tapped the beats or set the tempo
- **THEN** the beats are not moved

#### Scenario: The music barely asks for it
- **WHEN** the tracker wanders for several beats, goes on half a beat aside, and the music fits one side clearly better than the other
- **THEN** the whole song is counted on that side

#### Scenario: A real bar with half a beat less
- **WHEN** a song has one bar of 7/8 that the tracker follows at once
- **THEN** the beats after it are not moved unless the music clearly asks for it
