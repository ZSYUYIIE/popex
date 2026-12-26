## ADDED Requirements

### Requirement: The MIDI file marks the sections
The MIDI file SHALL have a marker at the bar line where each section of the score starts, with the text that the MusicXML shows there. A score without sections SHALL have no marker.

#### Scenario: A named chorus
- **WHEN** the musician names the section at bar 29 "Chorus" and downloads the MIDI file
- **THEN** the file has a marker "Chorus" at the start of bar 29

#### Scenario: The original prediction
- **WHEN** the musician downloads the original prediction of the same score
- **THEN** the marker at bar 29 has the letter that PopEx gave the section

#### Scenario: After a shorter bar
- **WHEN** a bar before the section has fewer beats than the others
- **THEN** the marker still lies on the bar line where the section starts
