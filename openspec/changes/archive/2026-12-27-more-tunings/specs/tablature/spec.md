## MODIFIED Requirements

### Requirement: Chosen tuning
The musician SHALL be able to choose a tuning for each fretted instrument from a fixed list, and fingering, validation, corrections and the MusicXML TAB staff SHALL all use that tuning. PopEx SHALL NOT claim to detect the tuning.

#### Scenario: Five-string bass
- **WHEN** the musician chooses the 5-string (B E A D G) bass tuning and rebuilds a score whose bass line plays C1
- **THEN** the C1 is fingered on string 5, fret 1, instead of being marked outside the range
- **AND** the MusicXML bass TAB staff has five lines tuned B0 E1 A1 D2 G2

#### Scenario: Standard tuning stays unchanged
- **WHEN** both instruments are left in standard tuning
- **THEN** the saved request, the score fingerprint and every score saved earlier are unchanged

#### Scenario: Changing the tuning marks the score out of date
- **WHEN** the musician changes a tuning after a score was built
- **THEN** the score is shown as out of date until it is rebuilt with the new tuning

#### Scenario: A band tuned to drop C
- **WHEN** the musician opens the tunings of bass and guitar
- **THEN** both offer Drop C, and a low C on either is the open lowest string

## ADDED Requirements

### Requirement: A tuning that reaches the notes is named
When notes of a tablature line have no place on the strings, the review SHALL name the nearest tuning of the list in which at least three of them, and at least half, would have one, and how many would still have none. It SHALL leave the choice to the musician and SHALL NOT say that the recording is tuned that way.

#### Scenario: Low D on a bass in standard tuning
- **WHEN** a bass line has eight notes on the D below the lowest string and is fingered in standard tuning
- **THEN** the review says that all of them would have a place in Drop D, to be chosen under Tablature if the bass is tuned that way

#### Scenario: One stray note
- **WHEN** only one note lies below the lowest string
- **THEN** the review says so and names no other tuning
