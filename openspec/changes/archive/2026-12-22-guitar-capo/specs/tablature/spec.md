## ADDED Requirements

### Requirement: Guitar capo
The musician SHALL be able to place a capo on guitar frets 1 to 9. Guitar tablature SHALL then count frets from the capo, using strings raised by the capo's fret, and the MusicXML SHALL tune the TAB staff to those strings and mark the capo's fret. PopEx SHALL NOT claim to detect a capo.

#### Scenario: Capo on fret 2
- **WHEN** the musician puts a capo on fret 2 and rebuilds, and the guitar line plays D4
- **THEN** D4 is fingered on string 2, fret 1 (B3 raised to C#4, plus one fret)
- **AND** the MusicXML guitar TAB staff's lowest line is tuned to F#2 and the part is marked "Capo 2"

#### Scenario: No capo is unchanged
- **WHEN** the capo is left at "No capo"
- **THEN** the saved request and score fingerprint are the same as without the choice

#### Scenario: Bass takes no capo
- **WHEN** a request puts a capo on bass
- **THEN** it is rejected
