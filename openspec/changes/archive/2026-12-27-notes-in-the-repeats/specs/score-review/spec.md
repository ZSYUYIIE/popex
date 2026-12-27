## ADDED Requirements

### Requirement: A note is corrected in the repeats too
For a chosen note that comes again where the same music is played, the page SHALL name those bars and SHALL let the musician have every change to the note made there too, as one step with one undo. This SHALL be off until the musician turns it on, SHALL work with a press and with the keyboard, and the notes meant SHALL be marked in the roll. Notes the musician has called right SHALL be left as they are, and a doubtful note SHALL take only doubtful ones along.

#### Scenario: A wrong note in every chorus
- **WHEN** a doubtful note comes again in bars 18 and 42, the musician ticks "Do the same in bars 18 and 42" and presses "Delete"
- **THEN** all three notes are gone, the next doubtful note is another one, and one "Undo" brings all three back

#### Scenario: Only this one
- **WHEN** the box is not ticked
- **THEN** a change is made to the chosen note alone

#### Scenario: Already seen to
- **WHEN** the musician has said that the note in bar 42 is right
- **THEN** a change to the note in the other bars leaves it as it is

#### Scenario: PopEx was sure of the other one
- **WHEN** a doubtful note is chosen and the same note in bar 42 is not doubtful
- **THEN** bar 42 is not named and its note stays

#### Scenario: A note that does not come again
- **WHEN** the chosen note has no repeat
- **THEN** the panel shows no box
