## MODIFIED Requirements

### Requirement: The lowest notes of a bass are known by their overtones
The bass line SHALL hold notes from B0 to Eb1 where their own harmonics are heard, in a full mix and in a bass stem, although the note model hears only overtones of most. A note that rings on SHALL NOT be written again. With fewer than three such notes, or none that the note model heard by itself, the line SHALL stay as heard. A note that a deep note replaces in a full mix SHALL stay among the chords.

#### Scenario: A five-string bass in a band
- **WHEN** a bass plays the low B in a mix with drums and chords
- **THEN** most of these notes are written as B0, not an octave higher

#### Scenario: A guitar plays the riff an octave above
- **WHEN** a distorted guitar plays the line of a bass in drop C in fifths, an octave above
- **THEN** the bass line has the low notes

#### Scenario: A bass that stays above
- **WHEN** the lowest note of a bass is E1 or higher
- **THEN** its line comes out as before

#### Scenario: A four-string bass in a finished mix
- **WHEN** some notes of a bass with four strings sound as if they were an octave lower, and the note model hears no note below E1
- **THEN** no note below E1 is written
