## ADDED Requirements

### Requirement: Notes can be short, held or accented
The musician SHALL be able to mark any note of any part as staccato, tenuto or accented, alone or with other notes at one press, and to make it plain again. The notation and the MusicXML SHALL show one sign for a chord and for a tied note. The draft SHALL NOT claim to have heard it.

#### Scenario: A horn stab
- **WHEN** the musician chooses the notes of a chord and marks them as accented
- **THEN** the sheet shows one accent at the chord, and one undo takes it back

#### Scenario: Moved to another line
- **WHEN** an accented bass note is moved to the melody
- **THEN** it keeps its accent, while a tap or a bend stays behind with the strings
