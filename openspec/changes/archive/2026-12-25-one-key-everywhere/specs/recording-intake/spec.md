## ADDED Requirements

### Requirement: The file picker shows one state
The page SHALL say in one place which file is chosen, or that none is, whether the file was picked or dropped. The control SHALL show the keyboard focus clearly.

#### Scenario: A dropped file
- **WHEN** the musician drops "Midnight Train.mp3" on the page
- **THEN** its name and size are shown, and nothing says that no file is chosen

#### Scenario: With the keyboard
- **WHEN** the button that chooses a file has the focus
- **THEN** an outline in the accent colour surrounds it
