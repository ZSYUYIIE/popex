## ADDED Requirements

### Requirement: Doubtful notes are grey on the notation page
The notation page SHALL draw the notes that are still doubtful with grey noteheads and SHALL say in words what the grey means and how many there are. The musician SHALL be able to turn the grey off, and the browser SHALL remember it. Notes the musician changed or confirmed SHALL be black. Printed pages and downloads SHALL have all notes in black.

#### Scenario: Read a real recording
- **WHEN** a draft with 124 doubtful notes is opened in the notation page
- **THEN** those notes are grey, and a checked box reads "Doubtful notes in grey (124)"

#### Scenario: A clean page
- **WHEN** the musician unchecks the box and opens the page again later
- **THEN** all notes are black

#### Scenario: Print it
- **WHEN** the musician prints the page while the grey is on
- **THEN** all notes on the paper are black

#### Scenario: Nothing doubtful
- **WHEN** no note of a score is doubtful
- **THEN** the page has no such box
