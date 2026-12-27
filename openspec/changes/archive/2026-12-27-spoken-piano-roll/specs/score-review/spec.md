## ADDED Requirements

### Requirement: What is chosen on the piano roll is spoken
When a note, drum hit, chord or missing note is chosen on the piano roll, a screen reader SHALL be told its name, bar and beat, and for a note its length, its line and whether it is doubtful. Flats and sharps SHALL be words. That nothing is chosen any more, and that there is no note before or after, SHALL be said too. The arrow keys SHALL reach the roll while a screen reader is running.

#### Scenario: From note to note
- **WHEN** the piano roll has the focus and the right arrow key is pressed
- **THEN** the next note is chosen, and "G3, bar 1, beat 3, 1 beat, accompaniment, doubtful" is announced

#### Scenario: The last note
- **WHEN** the last note is chosen and the right arrow key is pressed
- **THEN** it stays chosen, and it is said that this is the last note

### Requirement: Signs are not read out
A sign that only shows whether a section is open SHALL NOT be part of its name, and a field SHALL NOT be called invalid before it has been used.

#### Scenario: Reading the headings of a recording
- **WHEN** a screen reader reads the heading of a section that can be opened
- **THEN** it reads the heading and whether it is open, without "plus" or "minus"
