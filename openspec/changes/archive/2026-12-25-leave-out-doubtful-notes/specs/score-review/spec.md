## ADDED Requirements

### Requirement: Doubtful notes can be left out at once
While a draft has doubtful notes, the page SHALL offer to leave out all of them with one press. Notes that the musician confirmed or changed SHALL stay. It SHALL be one correction, so that one "Undo" brings all of them back, and the prediction SHALL stay as it was.

#### Scenario: A clean sheet
- **WHEN** the musician presses "Leave out the doubtful notes"
- **THEN** the piano roll, the notation and every download are without them, and the page says how many were left out

#### Scenario: What was checked stays
- **WHEN** the musician said of some doubtful notes that they are right, and then leaves out the rest
- **THEN** the confirmed notes are still in the score

#### Scenario: Drafted again
- **WHEN** the song is drafted again afterwards
- **THEN** the notes that are doubtful in the new draft are left out, until the musician undoes it
