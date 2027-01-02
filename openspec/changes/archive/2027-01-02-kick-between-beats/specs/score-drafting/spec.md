## ADDED Requirements

### Requirement: The beat lies on a kick that plays all the time
Where the kick plays between nearly all tracked beats and seldom on one of them, the score SHALL move its beats by half a beat onto the kick. A kick that is heard on many of the tracked beats as well SHALL move nothing.

#### Scenario: Dance music without a snare
- **WHEN** a song has a kick on every beat, and the tracker followed the open hi-hat between them
- **THEN** the bar lines of the score lie on the kick

#### Scenario: Metal with its kick all over the bar
- **WHEN** the tracked beats are right and the kick is heard between them more often than on them
- **THEN** the beats stay
