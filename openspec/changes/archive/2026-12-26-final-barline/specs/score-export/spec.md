## ADDED Requirements

### Requirement: Music ends with a final barline
Every part in the MusicXML and on the notation page SHALL end with a final barline, and no other bar SHALL have one.

#### Scenario: A separate part
- **WHEN** a musician downloads the drum part of a song
- **THEN** its last bar closes with a thin and a thick line, and the bars before it with a plain one

#### Scenario: The notation page
- **WHEN** a song is shown to its end on the notation page
- **THEN** every staff of the last bar closes with the final barline
