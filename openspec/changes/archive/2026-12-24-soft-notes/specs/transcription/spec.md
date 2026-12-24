## ADDED Requirements

### Requirement: Soft notes of the accompaniment are judged and kept
In a full mix, notes that the note model hears below its usual limit SHALL be judged one by one, and those that are probably played SHALL join the chords line with their own confidence. They SHALL NOT change the melody, the bass line or any note heard before, except that a note ends where a soft one of its pitch begins. A recording written as one line SHALL get none. Beat, bars, chords and key SHALL be told without them.

#### Scenario: An inner note of a chord
- **WHEN** a guitar chord sounds under a voice and drums and its middle note is soft
- **THEN** the chords line holds that note, marked as soft

#### Scenario: An overtone
- **WHEN** something is heard faintly where a loud low note has an overtone
- **THEN** it is not written
