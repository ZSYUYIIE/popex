## ADDED Requirements

### Requirement: Tablature settings say what they are
The review SHALL show one line for each instrument that can have tablature, with its line, tuning and capo as they are chosen now, and its settings under it when opened. The settings SHALL offer the lines this draft has, and keep showing an earlier choice this draft lacks. When the saved score was written with other tablature than is chosen now, drafting again SHALL be offered in the same place.

#### Scenario: Reading the settings
- **WHEN** the guitar follows the melody in DADGAD with a capo on fret 2
- **THEN** its line says "Melody, DADGAD, capo 2" without being opened

#### Scenario: A capo without tablature
- **WHEN** a capo is chosen and no guitar tablature
- **THEN** the line says so, because the chord shapes change

#### Scenario: Using a new choice
- **WHEN** the musician chooses a line for the guitar
- **THEN** "Draft again" stands under the instruments, and after it the score has guitar tablature
