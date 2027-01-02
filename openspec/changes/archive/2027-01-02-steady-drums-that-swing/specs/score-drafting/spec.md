## MODIFIED Requirements
### Requirement: Swung sixteenths are not written half as fast again
Where the drum hits fit a tempo half as fast again as the tracked one, the draft SHALL take it only if the snare has clearly more of a backbeat there than on the tracked beats.

#### Scenario: Hip-hop with swung sixteenths
- **WHEN** a groove at 85 has its snare on 2 and 4 and strokes late in the beat, which also lie on the sixteenths of 127
- **THEN** the draft stays at 85

#### Scenario: Fast metal tracked at two thirds of its speed
- **WHEN** the snare has its backbeat at 184 and not at the tracked 123
- **THEN** the draft is written at 184

## ADDED Requirements
### Requirement: Steady drums that swing mend a slipping beat
Where the drum hits of a whole song fall clearly better on the sixths of one steady beat than on the tracked beats, and kicks and snares point to one place as the beat, the score SHALL follow that steady beat.

#### Scenario: A machine with swung sixteenths
- **WHEN** hip-hop keeps exactly 85 beats a minute and the tracked beats slip by half a beat near its end
- **THEN** all beats lie on the drums

#### Scenario: A slow shuffle counted half as fast again
- **WHEN** no kick lies on the beat that the snares point to
- **THEN** the steady beat is not taken
