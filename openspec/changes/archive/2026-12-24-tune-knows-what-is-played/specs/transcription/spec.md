## ADDED Requirements

### Requirement: The tune is chosen among the notes that are played
In a full mix, how likely a note is played SHALL count in the choice of the melody, so that overtones stay out of it. A soft note that may be played SHALL be able to join the melody. It SHALL then carry the mark of soft notes, and beat, bars, chords and key SHALL be told without it.

#### Scenario: A soft end of a phrase
- **WHEN** the voice lets a phrase end so softly that only the second hearing finds the last note
- **THEN** the note is in the melody, marked as soft, and not among the chords as well

#### Scenario: An overtone above the voice
- **WHEN** a loud note has an overtone where the tune could go on
- **THEN** the overtone is not written as a note of the melody
