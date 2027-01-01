## ADDED Requirements

### Requirement: Words and dynamics at a bar
The musician SHALL be able to write one line of at most 60 characters at the start of any bar, to change it and to take it away. A dynamic at the start of the line SHALL be written as a dynamic under every part, and the rest as words once, above the first part. The sheet and the MusicXML SHALL show both. The draft SHALL NOT contain any of its own.

#### Scenario: A quieter verse
- **WHEN** the musician writes "mp let ring" at bar 9
- **THEN** bar 9 has the dynamic mp under every part and "let ring" above the first part, on the sheet and in the corrected MusicXML file

#### Scenario: Drafted again
- **WHEN** the song is drafted again and its bars are numbered differently
- **THEN** the words stand at the bar that starts at the same moment in the recording

#### Scenario: Beside a chord written as text
- **WHEN** a bar with the chord C7#9 also has the words "rit."
- **THEN** the sheet shows the words on a line of their own
