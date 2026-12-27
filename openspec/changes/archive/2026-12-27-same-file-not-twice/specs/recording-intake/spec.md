## ADDED Requirements

### Requirement: The same file is not added twice by accident
A file with the same content as that of a saved recording SHALL NOT become a second recording unless the musician asks for it once more. The page SHALL say which recording it is. A recording that could not be prepared SHALL NOT count.

#### Scenario: The folder is chosen again
- **WHEN** three files are added and two of them are here already
- **THEN** one recording is made, and the page names the two and offers to add them a second time with one more press

#### Scenario: A copy with another name
- **WHEN** a renamed copy of a saved file is added
- **THEN** the page names the recording that was made of it

#### Scenario: On purpose
- **WHEN** the musician presses "Upload and prepare" once more
- **THEN** the file becomes a recording of its own
