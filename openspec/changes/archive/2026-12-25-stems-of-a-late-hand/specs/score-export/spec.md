## MODIFIED Requirements

### Requirement: Rhythms read like printed music
MusicXML exports and the notation view SHALL write rests for the gaps in the main voice of each staff, a whole-bar rest for a bar with nothing written, each note's value with dots and ties, and beams by beat. A whole-bar rest SHALL stand in the same voice as the notes of its staff. Writing the rhythm SHALL NOT change when any note sounds. A rest SHALL mean that nothing is written there, not that the recording is silent.

#### Scenario: Off-beat notes in 4/4
- **WHEN** a bar holds only an eighth on the "and" of beat 1 and a quarter on beat 3
- **THEN** it reads eighth rest, eighth, quarter rest, quarter, quarter rest

#### Scenario: Eighths in 6/8
- **WHEN** a 6/8 bar holds six eighths
- **THEN** they are beamed in two groups of three

#### Scenario: A length across the middle of the bar
- **WHEN** a note in 4/4 lasts from the "and" of beat 2 to beat 4
- **THEN** it is written as an eighth tied to a quarter

#### Scenario: A rock drum bar
- **WHEN** hi-hats play eighths over a kick on beats 1 and 3 and a snare on beats 2 and 4
- **THEN** the hi-hats and snares are beamed in fours and the kicks are quarter notes

#### Scenario: An older score
- **WHEN** a score saved by an earlier version is downloaded or opened in the notation view
- **THEN** its rhythms are written this way without drafting again

#### Scenario: A right hand that starts later
- **WHEN** the right hand of an accompaniment is silent in the first bar and plays single notes below the middle line after it
- **THEN** their stems point up, as in any staff with one voice
