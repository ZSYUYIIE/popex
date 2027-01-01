## ADDED Requirements

### Requirement: The kick of a samba says where the beat is
When the kick of a song plays twice in every beat, a sixteenth apart, all the time and hardly anywhere else, the draft SHALL take the later of the two as the beat. Below 82 beats a minute the draft SHALL be written twice as fast, as a bossa nova. Snares between the beats SHALL NOT move such beats. A tempo or beats that the musician gave SHALL come first.

#### Scenario: A samba followed beside its beat
- **WHEN** a samba with the kick on every beat and a sixteenth before it is followed on the earlier kick
- **THEN** the beats are moved to the later kick before the bars are found

#### Scenario: A bossa nova followed at half its speed
- **WHEN** a bossa nova at 140 is followed at 70
- **THEN** it is written at 140

#### Scenario: Running sixteenths
- **WHEN** the kick plays every sixteenth
- **THEN** it says nothing about the beat
