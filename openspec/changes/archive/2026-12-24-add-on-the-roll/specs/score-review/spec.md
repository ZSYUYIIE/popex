## ADDED Requirements

### Requirement: Missing notes are added where they are missing
A press on an empty place of the piano roll SHALL propose a note of that pitch, bar and beat. The proposal SHALL be marked in the roll, name the note, and let the musician choose its length and line before it is added. A proposal SHALL NOT change the score. The keyboard SHALL offer the same, and the rows of the roll SHALL be named so that a pitch can be read.

#### Scenario: A gap in the bass
- **WHEN** the musician presses the row of G2 at beat 3 of bar 2 near other bass notes, and then "Add G2"
- **THEN** the note is part of the bass line of the score, it is chosen in the roll, and "Undo" removes it

#### Scenario: Changing one's mind
- **WHEN** the musician presses an empty place and then "Cancel", Escape or another note
- **THEN** nothing was added

#### Scenario: With the keyboard
- **WHEN** a note is chosen and the musician presses N, the up arrow and Enter
- **THEN** a note a semitone higher stands right after the chosen one

#### Scenario: A narrow screen
- **WHEN** a beat is narrower than a quarter of it could be pressed
- **THEN** the proposal starts on a half beat, and the arrows or "Earlier" and "Later" place it finer
