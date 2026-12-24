## ADDED Requirements

### Requirement: A recording can be renamed
The musician SHALL be able to give a recording another name in its place on the page. The new name SHALL be used wherever the recording is named, its notation, printed pages and downloads among them. Renaming SHALL change nothing else and SHALL NOT make the score out of date. The name of the uploaded file SHALL still be shown.

#### Scenario: A better name
- **WHEN** the musician presses "Rename", types "Midnight Train" and presses Enter
- **THEN** the card, the notation page and the next download carry that name, and the score is unchanged

#### Scenario: Progress updates while typing
- **WHEN** the list is refreshed while a name is being typed
- **THEN** what was typed is still there

#### Scenario: No name
- **WHEN** the field is empty and "Save" is pressed
- **THEN** the page asks for a name and the old one stays
