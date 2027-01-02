## ADDED Requirements

### Requirement: The musician sets where the time signature changes
The musician SHALL be able to give the song from a bar on its own time signature, in quarters or eighths, up to the next change. The draft SHALL count the bars of each part from its start and print the time signature at each change. The choice SHALL be saved apart from what was heard, SHALL move with the bar lines and SHALL be removable. Songs in 6/8 or 12/8 SHALL NOT be offered it.

#### Scenario: A part in 7/8
- **WHEN** the musician sets 7/8 from bar 12 and 4/4 from bar 25 and drafts again
- **THEN** bars 12 to 24 are written in 7/8 and the others in 4/4

#### Scenario: A time signature for the whole song
- **WHEN** the musician then chooses one time signature for the song
- **THEN** the changes are removed

#### Scenario: The same time signature again
- **WHEN** the musician sets a time signature that the bar already has
- **THEN** PopEx refuses it and says so
