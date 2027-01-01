## ADDED Requirements

### Requirement: Notes can have a fermata, an ornament or a marcato
The musician SHALL be able to mark any note of any part with a marcato, a fermata, a trill, a mordent with the note below or above, or a turn, alone or with other notes at one press, and to take the sign away. The notation and the MusicXML SHALL show one sign for a chord and for a tied note. The draft SHALL NOT claim to have heard it.

#### Scenario: The last chord is held
- **WHEN** the musician marks the notes of the last chord with a fermata and the chord is tied over a bar line
- **THEN** the sheet shows one fermata, at the last of the tied chords

#### Scenario: A trill in a melody
- **WHEN** the musician marks a melody note as trilled
- **THEN** the sheet shows tr above it and the corrected MusicXML file has a trill mark
