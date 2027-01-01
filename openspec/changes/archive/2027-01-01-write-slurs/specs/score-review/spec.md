## ADDED Requirements

### Requirement: Slurs over any notes
The musician SHALL be able to slur a note of a part without strings to the next note of its line, alone or with other notes at one press, and to take the slur away. Notes slurred one after the other SHALL be under one slur, which ends at the last chosen note. The notation and the MusicXML SHALL show it, and SHALL NOT hold a slur without its end. The draft SHALL NOT contain any of its own.

#### Scenario: A phrase in one breath
- **WHEN** the musician chooses five notes of the melody and slurs them
- **THEN** one slur goes from the first to the fifth note, on the sheet and in the corrected MusicXML file

#### Scenario: Nothing follows
- **WHEN** no note of the line starts within two beats after a note ends
- **THEN** that note cannot be slurred to the next one
