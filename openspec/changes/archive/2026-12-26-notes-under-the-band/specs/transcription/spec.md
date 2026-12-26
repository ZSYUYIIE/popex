## MODIFIED Requirements

### Requirement: Soft notes of the accompaniment are judged and kept
In a full mix, notes that the note model hears below its usual limit SHALL be judged one by one, and those that are probably played SHALL join the chords line with their own confidence. They SHALL NOT change the melody, the bass line or any note heard before, except that a note ends where a soft one of its pitch begins. A recording written as one line SHALL get none. Beat, bars and key SHALL be told without them.

#### Scenario: An inner note of a chord
- **WHEN** a guitar chord sounds under a voice and drums and its middle note is soft
- **THEN** the chords line holds that note, marked as soft

#### Scenario: An overtone
- **WHEN** something is heard faintly where a loud low note has an overtone
- **THEN** it is not written

#### Scenario: A chord note that is covered at once
- **WHEN** a note of the accompaniment is struck clearly in a full mix and the band covers what follows
- **THEN** it is among the notes that are judged, and written when it was probably played

### Requirement: The tune is chosen among the notes that are played
In a full mix, how likely a note is played SHALL count in the choice of the melody, so that overtones stay out of it. A soft note that may be played SHALL be able to join the melody. It SHALL then carry the mark of soft notes, and beat, bars and key SHALL be told without it.

#### Scenario: A soft end of a phrase
- **WHEN** the voice lets a phrase end so softly that only the second hearing finds the last note
- **THEN** the note is in the melody, marked as soft, and not among the chords as well

#### Scenario: An overtone above the voice
- **WHEN** a loud note has an overtone where the tune could go on
- **THEN** the overtone is not written as a note of the melody

### Requirement: An accompaniment stem is judged like a full mix
The notes of a separated accompaniment SHALL be judged by their partials, by what is usual in the recording and by a second look at the notes around them, as in a full mix. Soft notes that are heard only at a lower limit and are probably played SHALL join it with the mark of soft notes, and beat, bars and key SHALL be told without them.

#### Scenario: A soft inner note in a stem
- **WHEN** a guitar plays a chord whose middle note only the second hearing finds
- **THEN** the note is in the accompaniment, marked as soft

#### Scenario: Remains of the bass
- **WHEN** the separation leaves a faint bass in the accompaniment stem
- **THEN** its overtones are marked and left out of the score
