## ADDED Requirements

### Requirement: Bars follow a change of tempo
Where a song with drums clearly goes on at a tempo at least 4% faster or slower, at once or over some seconds, the bars on both sides SHALL follow their own tempo, and a review note SHALL name the place. A song at one tempo SHALL keep its bars. Beats or a tempo that the musician set SHALL be followed as they are.

#### Scenario: The second half is faster
- **WHEN** a song plays 45 seconds at 105 beats per minute and goes on at 112
- **THEN** the bar lines follow the music before and after the change, and a review note names its time

#### Scenario: The song slows down over some seconds
- **WHEN** a song slows down by a tenth over twenty seconds
- **THEN** its bars get longer step by step there

#### Scenario: One tempo
- **WHEN** a song keeps its tempo
- **THEN** it has the same bars as without this
