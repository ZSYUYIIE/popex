## ADDED Requirements

### Requirement: Several notes are changed together
The musician SHALL be able to choose several notes of the piano roll with the mouse, by touch and with the keyboard alone. The page SHALL say how many are chosen and in which bars and lines, and SHALL offer the corrections of a single note for all of them. Such a change SHALL be saved whole or not at all, and one undo SHALL take it back. Choosing notes SHALL NOT change the score.

#### Scenario: A phrase in the wrong line
- **WHEN** the musician draws a box around five notes of the accompaniment and presses "To the melody"
- **THEN** all five are in the melody, they stay chosen, and one "Undo" puts them back

#### Scenario: On a phone
- **WHEN** a note is chosen and the musician presses "Choose more notes" and then two other notes
- **THEN** three notes are chosen, and pressing one of them again takes it out

#### Scenario: With the keyboard
- **WHEN** the musician presses X on a note, walks two notes on, presses X again and then the up arrow with Shift
- **THEN** both notes are an octave higher and the note between them is as it was

#### Scenario: One of them cannot move
- **WHEN** one of the chosen notes stands on the first beat of the song
- **THEN** "Earlier" is not available for them

#### Scenario: A press beside the notes
- **WHEN** several notes are being chosen and the musician presses an empty place
- **THEN** the chosen notes stay chosen and no note is proposed
