## ADDED Requirements

### Requirement: Applause around the music is not written
Where a recording starts or ends with an audience for about three seconds or more, the notes and drum hits heard there SHALL be left out, and the review SHALL say how many seconds. Music at the ends of a recording SHALL be kept, also when only drums play. Applause between the two ends SHALL NOT be looked for.

#### Scenario: A live recording
- **WHEN** a song has thirteen seconds of applause before it and twenty after it
- **THEN** the first bar is the first bar of the music, and no bars are written for the applause

#### Scenario: Drums first
- **WHEN** a song starts with drums alone
- **THEN** their bars are written
