## MODIFIED Requirements

### Requirement: Chosen tuning
The musician SHALL be able to choose a tuning for each fretted instrument from a fixed list, and fingering, validation, corrections and the MusicXML TAB staff SHALL all use that tuning. PopEx SHALL NOT claim to detect the tuning.

#### Scenario: Five-string bass
- **WHEN** the musician chooses the 5-string (B E A D G) bass tuning and rebuilds a score whose bass line plays C1
- **THEN** the C1 is fingered on string 5, fret 1, instead of being marked outside the range
- **AND** the MusicXML bass TAB staff has five lines tuned B0 E1 A1 D2 G2

#### Scenario: Open and dropped tunings
- **WHEN** the musician chooses Open D, Open E or Drop C for the guitar, or whole step down for the bass
- **THEN** the open strings of that tuning are fingered at fret 0 and the review page offers the same tunings as the server

#### Scenario: Standard tuning stays unchanged
- **WHEN** both instruments are left in standard tuning
- **THEN** the saved request, the score fingerprint and every score saved earlier are unchanged

#### Scenario: Changing the tuning marks the score out of date
- **WHEN** the musician changes a tuning after a score was built
- **THEN** the score is shown as out of date until it is rebuilt with the new tuning
