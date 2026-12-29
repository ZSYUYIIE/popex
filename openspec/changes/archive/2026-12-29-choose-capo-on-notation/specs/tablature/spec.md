## ADDED Requirements

### Requirement: A guitarist can choose a capo on the notation page
The notation page SHALL offer No capo and frets 1 to 9 wherever the score or part carries guitar TAB or can display guitar chord shapes. It SHALL show the capo of the saved score. A change SHALL keep the other tablature choices, write the score again and return to the same part and bars.

#### Scenario: Playing from guitar TAB
- **WHEN** the musician chooses fret 2 beside Tuning while reading bars 5 to 8 of the guitar part
- **THEN** the same bars show the TAB counted from fret 2 and the chord shapes for that capo
- **AND** the full score also offers that capo

#### Scenario: Playing from chord symbols alone
- **WHEN** there is no guitar TAB and the only chords change within a bar
- **THEN** the musician can choose a capo for their shapes and remove it again without adding a guitar line

#### Scenario: No guitar markings
- **WHEN** the musician reads a drum part, a line written for a different instrument or a part whose shapes appear on a separate guitar TAB
- **THEN** no capo is offered

#### Scenario: The score cannot be written
- **WHEN** a capo change fails to rebuild the score
- **THEN** the page explains the failure and keeps the displayed music and its previous capo selection
