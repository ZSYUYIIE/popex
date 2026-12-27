## ADDED Requirements

### Requirement: The lowest notes of a bass are known by their overtones
The bass line SHALL hold notes from B0 to Eb1 where their own harmonics are heard, in a full mix and in a bass stem, although the note model hears only overtones of them. A note that rings on SHALL NOT be written again. A recording with fewer than three such notes SHALL keep the line as it was heard. A note that a deep note replaces in a full mix SHALL stay among the chords.

#### Scenario: A five-string bass in a band
- **WHEN** a bass plays the low B in a mix with drums and chords
- **THEN** most of these notes are written as B0, not an octave higher

#### Scenario: A guitar plays the riff an octave above
- **WHEN** a distorted guitar plays the line of a bass in drop C in fifths, an octave above
- **THEN** the bass line has the low notes

#### Scenario: A bass that stays above
- **WHEN** the lowest note of a bass is E1 or higher
- **THEN** its line comes out as before
