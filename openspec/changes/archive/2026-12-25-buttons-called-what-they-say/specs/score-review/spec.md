## ADDED Requirements

### Requirement: Controls are called what they say
Every button, link and menu with a visible label SHALL have that label, word for word, in the name that voice control and screen readers use. The name MAY add what the control acts on.

#### Scenario: Steering by voice
- **WHEN** a musician who uses voice control says "click From here" on the notation page
- **THEN** the music plays from the chosen bar on

#### Scenario: Many notes, the same buttons
- **WHEN** a screen reader reaches the button "Higher" under the piano roll
- **THEN** its name begins with "Higher" and says which note it raises
