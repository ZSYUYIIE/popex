## ADDED Requirements

### Requirement: Steady drums mend a slipping beat
Where the drum hits of a whole song fall far better on the sixteenths of one steady tempo than on the tracked beats, and its kicks and snares lie on beats of that tempo, the score SHALL follow these beats and SHALL say so in the review notes. This SHALL hold for a tempo the musician chose as well. Otherwise the tracked beats SHALL stay.

#### Scenario: A tracker a few percent off
- **WHEN** a song keeps 125 beats a minute and the tracked beat runs at 120 and jumps every few bars
- **THEN** the bars follow the drums at 125, and a review note says that the beat slipped

#### Scenario: A song that waits
- **WHEN** the band waits for part of a beat in the middle of a song and the tracked beat follows it
- **THEN** the tracked beats stay

#### Scenario: Only hi-hats
- **WHEN** no kick and no snare is heard
- **THEN** the tracked beats stay
