## ADDED Requirements

### Requirement: A typed tempo keeps the beats found at it
Where the musician gives a tempo for a song with drums that is at most 4% beside the one the draft finds by itself, the draft SHALL keep its beats and bars. At twice or half of that tempo it SHALL divide or join the found beats and look for the bars again. At any other tempo it SHALL follow the sound at the given one.

#### Scenario: The tempo it already has
- **WHEN** a song with drums is drafted at 100 beats a minute and the musician types 100
- **THEN** beats and bars stay as they were

#### Scenario: Twice as fast
- **WHEN** the musician types 200 for the same song
- **THEN** every beat is divided in two and the bars are written at 200
