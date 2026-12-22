## ADDED Requirements

### Requirement: Shapes for a chosen capo
When the musician has chosen a guitar capo, the score SHALL show, beside each chord symbol it fully understands, the shape that sounds that chord behind the capo, counting a guitar tuned a half or whole step down. Chord symbols SHALL stay at concert pitch in the review, the notation, corrections and exports. Shapes SHALL be derived from the score being shown, SHALL NOT be exported as MusicXML harmony, and PopEx SHALL NOT recommend a capo or substitute easier chords.

#### Scenario: Capo on fret 3
- **WHEN** a score in Eb major with a capo on fret 3 has the chords Eb, Bb, Cm and Ab
- **THEN** their shapes are C, G, Am and F
- **AND** the MusicXML harmony still names Eb, Bb, Cm and Ab, and the guitar part carries the shapes as bracketed words

#### Scenario: Playing from chord symbols without guitar tablature
- **WHEN** a capo is chosen and no line has guitar tablature
- **THEN** the shapes and the capo mark are written with the chord symbols

#### Scenario: A lowered guitar
- **WHEN** the guitar is tuned a half step down and the capo is on fret 1
- **THEN** each shape has the same name as its concert chord

#### Scenario: Correcting a chord
- **WHEN** the musician changes a bar's chord symbol
- **THEN** the shape shown for that bar follows the corrected chord

#### Scenario: Text that is not understood
- **WHEN** a chord symbol is text the strict parser does not understand
- **THEN** it is shown unchanged and gets no shape

#### Scenario: No capo
- **WHEN** no capo is chosen
- **THEN** no shapes are shown and the exports are unchanged
