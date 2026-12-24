## ADDED Requirements

### Requirement: Notes are corrected where they are seen
In a score that can be corrected, a note of the piano roll SHALL be chosen by a press on or near it, or with the keyboard. The page SHALL say which note is chosen and offer its corrections beside the roll, each as one press that can be undone. Corrections made in quick succession SHALL all be kept, in their order. Choosing a note SHALL NOT change the score.

#### Scenario: A note an octave too low
- **WHEN** the musician presses the note in the roll and then "Octave up"
- **THEN** the note is an octave higher in the roll, the table and the notation, it stays chosen, and "Undo" takes it back

#### Scenario: With the keyboard
- **WHEN** the roll has the keyboard and the musician walks to a note with the right arrow and presses the up arrow four times quickly
- **THEN** the note is four semitones higher

#### Scenario: Past the shown bars
- **WHEN** the next note stands after the last shown bar, or a note is moved there
- **THEN** the page shows the bars of that note

#### Scenario: Nowhere to go
- **WHEN** a note stands on the first beat of the song or is a sixteenth long
- **THEN** "Earlier" or "Shorter" is not available
