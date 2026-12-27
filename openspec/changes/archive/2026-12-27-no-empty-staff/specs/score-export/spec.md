## ADDED Requirements

### Requirement: Every staff has something to read
A score SHALL have no staff that holds only rests from the first bar to the last because the program needs a place for tempo or chord symbols. These, the section letters and the capo SHALL stand above the first part that has notes. Chord symbols SHALL NOT stand above the drums in the full score: where the drums are the only part, they SHALL have a staff called "Chords".

#### Scenario: Bass and drums
- **WHEN** a song has a bass with tablature, drums and chord symbols, and no melody
- **THEN** its score has the parts Bass and Drum kit, and tempo and chord symbols stand above the bass

#### Scenario: Drums and chords
- **WHEN** a song has drums and chord symbols, and no other notes
- **THEN** its score has a staff "Chords" above the drum kit

#### Scenario: Drums alone
- **WHEN** a song has drums only and no chord symbols
- **THEN** its score has the drum kit alone, with the tempo
