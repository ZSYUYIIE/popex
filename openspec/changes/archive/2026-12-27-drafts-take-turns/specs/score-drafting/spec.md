## ADDED Requirements

### Requirement: Recordings take turns
PopEx SHALL draft one recording at a time and SHALL make one uploaded file ready at a time. Next SHALL be the first in the line whose audio is ready, and before it a recording that already has a score. The page SHALL answer as quickly with a long line as without one. A recording that waits SHALL say so and how many come before it, SHALL not show progress, and can be deleted.

#### Scenario: Four songs at once
- **WHEN** four recordings are added in a row
- **THEN** the first is drafted, the others say how many come before them, and each follows by itself

#### Scenario: A slow link
- **WHEN** the first in the line is still being downloaded and the second is ready
- **THEN** the second is drafted meanwhile

#### Scenario: Another tempo
- **WHEN** ten recordings wait and the musician changes the tempo of a finished score and drafts it again
- **THEN** it is drafted right after the one that is being drafted now
