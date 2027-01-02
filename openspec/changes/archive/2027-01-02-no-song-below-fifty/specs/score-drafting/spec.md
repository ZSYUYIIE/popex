## ADDED Requirements
### Requirement: No song with drums is written below fifty by itself
In 4/4 with drums, tracked pulses slower than 100 a minute SHALL be counted as beats and never as eighths. A slower tempo that the musician sets SHALL be followed.

#### Scenario: A jazz ballad at 76
- **WHEN** a ballad with a ride cymbal is tracked at 76 beats a minute and looks like a slower song counted in eighths
- **THEN** it is written at 76, not at 38

#### Scenario: A ballad tracked in eighths
- **WHEN** a song at 60 is tracked at 120 and its drums play the groove of a slow song
- **THEN** it is written at 60
