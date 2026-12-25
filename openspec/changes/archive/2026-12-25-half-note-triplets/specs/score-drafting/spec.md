## MODIFIED Requirements

### Requirement: Readable rhythm with stated limits
Each source line SHALL be written on eighths unless its notes show sixteenths. Clear swing, triplets, sextuplets, quarter-note triplets and half-note triplets SHALL be written as such, and notes moved notably to fit the written rhythm SHALL be counted in warnings.

#### Scenario: Off-grid notes
- **WHEN** notes start more than 50 ms from the written grid
- **THEN** the score says how many note starts moved

#### Scenario: Three notes over a bar
- **WHEN** a line plays three equal notes over a bar of four, on the thirds of two half notes
- **THEN** the MusicXML writes them as three half notes in one bracketed triplet group, with no ties
