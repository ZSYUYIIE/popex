## MODIFIED Requirements

### Requirement: Doubtful notes are grey on the notation page
The notation page SHALL draw notes that are still doubtful with grey noteheads, and chord symbols that are still doubtful in grey with a question mark, and SHALL say in words what the grey means and how many of both there are in the part and the bars shown. The musician SHALL be able to turn the grey off, and the browser SHALL remember it. What the musician changed or confirmed SHALL be black. Printed pages and downloads SHALL be all black, without question marks.

#### Scenario: Read a real recording
- **WHEN** a draft with 124 doubtful notes is opened in the notation page
- **THEN** those notes are grey, and a checked box reads "Doubtful in grey: 124 notes"

#### Scenario: One part of the score
- **WHEN** the bass part has 20 of the 274 doubtful notes and is shown alone
- **THEN** the box reads "Doubtful in grey: 20 notes"

#### Scenario: A chord that may be another one
- **WHEN** the score has a doubtful Am on beat 1 of a bar
- **THEN** the page shows a grey "Am?" there, and a black "Am" once the musician says that it is right

#### Scenario: A clean page
- **WHEN** the musician unchecks the box and opens the page again later
- **THEN** all notes and chords are black

#### Scenario: Print it
- **WHEN** the musician prints the page while the grey is on
- **THEN** all notes and chords on the paper are black

#### Scenario: Nothing doubtful
- **WHEN** no note and no chord of a score is doubtful
- **THEN** the page has no such box
