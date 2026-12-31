## ADDED Requirements

### Requirement: The library follows corrections
The library SHALL say the key and the sections of the corrected score of a version, as its comparison does. The predicted ones SHALL be kept and said again when the corrections are undone or reset. A correction to one version SHALL NOT change what is said about another. The page SHALL follow a correction without being reloaded.

#### Scenario: A section is started by hand
- **WHEN** the musician starts a third section in a version that had two
- **THEN** its row and an open comparison both show three sections, and the row of the other version stays as it was

#### Scenario: Undone
- **WHEN** the corrections of a version are undone or reset
- **THEN** its row says the predicted key and sections again

#### Scenario: Corrections that cannot be read
- **WHEN** the corrections of a version are damaged
- **THEN** the library still opens and says what was predicted
