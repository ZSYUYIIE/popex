## ADDED Requirements
### Requirement: Without drums the notes divide the beat evenly
In a song without drums whose tempo nobody set, the draft SHALL look for another tempo when the notes lie on neither halves nor quarters of the followed beats. It SHALL take one only where the notes clearly do and the bars fit about as well or better. Where the notes lie on thirds, the bars at the new tempo SHALL also count four and fit clearly better.

#### Scenario: A plucked pattern leads the tracker astray
- **WHEN** a song without drums at 143 has low notes every beat and a half, and its beat was followed at 95
- **THEN** it is written at 143

#### Scenario: A beat that is divided in three
- **WHEN** a piece in 6/8 was followed at its dotted quarters
- **THEN** its tempo stays

#### Scenario: The musician sets the tempo
- **WHEN** they set 95 for the first song
- **THEN** the beat is followed at about 95, and no other tempo is looked for
