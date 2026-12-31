## ADDED Requirements

### Requirement: Drums that cannot be told apart can be written
When a drum hit is added or corrected, the musician SHALL also be able to choose high tom, floor tom, side stick, hi-hat with the foot, ride cymbal, hand clap, tambourine, shaker and cowbell. Each SHALL have a place and notehead of its own on the percussion staff, its own MIDI sound and its name in the MusicXML. A draft SHALL keep to the broad voices that PopEx can tell apart.

#### Scenario: A clap on the backbeat
- **WHEN** the musician changes a "Snare or middle drum" on beat 2 to "Hand clap"
- **THEN** the notation, the MIDI file and the written notes have a clap there, and "Undo" brings the snare back

#### Scenario: A ride in a groove
- **WHEN** the musician writes a ride pattern in one bar and copies the drums to the next bars
- **THEN** those bars have the ride too

#### Scenario: What PopEx hears
- **WHEN** a score is drafted
- **THEN** none of these sounds is claimed, and a cymbal is still written as "Cymbal or similar"
