## ADDED Requirements

### Requirement: A repeated note of the tune is written as often as it is played
In the melody of a full mix, a note that is sung or played again on the same pitch SHALL be a new note where its own harmonics, the sounds beside them and the rhythm of the tune say so. A held note that only wavers or swells SHALL stay one note, also where the note model reports it in pieces. A rest before a repeated note SHALL stay a rest.

#### Scenario: Two syllables on one pitch
- **WHEN** a tune over chords, bass and drums plays the same note four times in a bar without a rest
- **THEN** the melody has four notes in that bar

#### Scenario: A held note over drums
- **WHEN** the tune holds a note for a bar while drums play every beat
- **THEN** the melody has one note in that bar
