## ADDED Requirements

### Requirement: A tempo that may be twice as fast is said
Where a score without drums keeps the tracked tempo but its notes fit half of it nearly as well, the score SHALL carry the slower tempo, and a review note SHALL name both tempos and the setting that changes them. The Tempo setting SHALL show the slower tempo without being opened and offer it first. Nothing SHALL be said when the musician set or tapped the tempo, or when drums keep the beat.

#### Scenario: A ballad that could be counted either way
- **WHEN** a song without drums is tracked at 116, has a chord on every tracked beat and little between them
- **THEN** it is written at 116, a review note names 58, and the Tempo setting reads "Or perhaps 58"

#### Scenario: Clear quarters
- **WHEN** the same song has chords on the eighths between the beats as well
- **THEN** no slower tempo is named

#### Scenario: The musician decides
- **WHEN** the musician sets the tempo, to either of the two
- **THEN** the score follows it and no other tempo is named

#### Scenario: Earlier scores
- **WHEN** a score was saved before schema 28
- **THEN** it opens as before and is not marked out of date for this
