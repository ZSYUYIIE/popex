## ADDED Requirements

### Requirement: Beats that stumble are followed at another tempo
When the tracked beats of a recording come unevenly, and the beat runs much more evenly at 3/4, 2/3, 4/3 or 3/2 of that tempo on attacks about as strong, the score SHALL follow that tempo. Where the snare tells the tempo, it SHALL decide first. A tempo the musician chose or tapped SHALL never be changed. A review note SHALL name the first tempo.

#### Scenario: A song with brushes
- **WHEN** a song at 84 beats per minute without clear snares is tracked at 126, with beats that come now early, now late
- **THEN** the score is written at 84 and a review note names 126

#### Scenario: A player who stretches time
- **WHEN** the beats of a piano piece come unevenly because the player stretches time, and no other tempo runs more evenly
- **THEN** the tracked beats stay

#### Scenario: Even beats
- **WHEN** the tracked beats run evenly
- **THEN** no other tempo is tried
