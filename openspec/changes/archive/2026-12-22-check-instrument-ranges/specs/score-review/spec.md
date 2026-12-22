## ADDED Requirements

### Requirement: Instrument range checks

Notes on the vocal and bass lines SHALL be checked against the usual range of the instrument the line comes from, and notes outside it SHALL be flagged for review without being changed. The vocal range is E2 to C6 and the bass range is B0 to G4. The check SHALL be derived from the score being shown, corrections included, and SHALL NOT alter saved scores or predictions.

#### Scenario: A bass harmonic is flagged with a suggested octave
- **WHEN** a bass-line note sounds at E5 between bass-line notes around E2 and A2
- **THEN** the review marks it as above the usual bass range (G4)
- **AND** it suggests E2, the in-range octave within a fifth of its neighbours, without moving the note

#### Scenario: No suggestion without nearby evidence
- **WHEN** no octave of a flagged note lies inside the range within a fifth of the median of its in-range neighbours, or it has no in-range neighbours
- **THEN** the note is flagged with no suggested octave

#### Scenario: Using the suggestion is an ordinary correction
- **WHEN** the musician, while editing, chooses "Use E2" on a flagged note
- **THEN** a pitch correction to E2 is saved and can be undone like any other correction
- **AND** the flag disappears because the corrected score is checked again

#### Scenario: Other lines are not judged
- **WHEN** a note comes from the accompaniment stem or the rest of the full mix
- **THEN** it is not range-checked, since no single instrument is known for it
