## ADDED Requirements

### Requirement: Bars stay with a moving tempo
Where a recording's tempo moves, bar lines SHALL stay with the tracked beats as the tempo swings, slows down or changes, while single early or late beats are evened out. A steady recording SHALL keep one even grid.

#### Scenario: A tempo that breathes
- **WHEN** a performance speeds up and slows down by 4% over every seven bars
- **THEN** its grid beats are typically closer to the played beats than the tracked ones

#### Scenario: Played to a click
- **WHEN** one straight line explains the tracked beats
- **THEN** all beats of the grid are equally long
