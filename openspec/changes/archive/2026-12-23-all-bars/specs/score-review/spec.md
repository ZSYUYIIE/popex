## ADDED Requirements

### Requirement: Every bar can be reviewed
The musician SHALL be able to reach every bar of a score to see, hear and correct it, whatever the length of the song. A song longer than 24 bars SHALL be shown a part at a time: by its sections when they cover the whole song, otherwise sixteen bars at a time. The piano roll and the bar table SHALL show the same bars with their real numbers, and the choice SHALL work with mouse and keyboard and stay through corrections and page updates.

#### Scenario: The last chorus
- **WHEN** a score has 100 bars and the musician chooses the last part
- **THEN** its bars are in the table and in the piano roll, and a note in bar 97 can be played, corrected and undone there

#### Scenario: Step by step
- **WHEN** the musician presses "Later" again and again from the first bars
- **THEN** every bar of the song is shown exactly once, and the keyboard focus stays on the button

#### Scenario: A named section
- **WHEN** the musician has named a section "Chorus"
- **THEN** its bars can be chosen under that name

#### Scenario: A short song
- **WHEN** a score has 24 bars or fewer
- **THEN** all of them are shown and there is nothing to choose
