## ADDED Requirements

### Requirement: Choices about the count speak of what is heard
To move the bar lines, the musician SHALL choose the beat on which the higher click falls instead of 1, and in 6/8 and 12/8 the eighth. After a choice, the page SHALL say what it does and that the song has to be drafted again, and a notice that the score is out of date SHALL NOT take the place of that. A shorter bar SHALL be named by the bar on screen in which it starts.

#### Scenario: The click falls on beat 2
- **WHEN** a 4/4 score's higher click falls on what the musician counts as beat 2, and they press "beat 2" and draft again
- **THEN** every bar starts three beats later, on beat 1

#### Scenario: 12/8
- **WHEN** a score is in 12/8
- **THEN** the choices are 4, 7 and 10

#### Scenario: A mark not drafted yet
- **WHEN** bar 12 was marked as two beats long with the bars after it right, and the song has not been drafted again
- **THEN** the list names bar 12, although the shorter bar starts nearer to the bar line of bar 13
