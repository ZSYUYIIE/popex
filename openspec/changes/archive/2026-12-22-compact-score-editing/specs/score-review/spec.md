## ADDED Requirements

### Requirement: Compact editing layout

While a musician edits a draft, the measure review SHALL keep each control beside what it changes and fit the page width on a desktop-width screen. Notes SHALL be named by the musical line they come from, not by internal source categories.

#### Scenario: Editing fits the panel
- **WHEN** the musician turns on Edit score on a 1280-pixel-wide screen
- **THEN** the measure table needs no sideways scrolling
- **AND** each bar's harmonic evidence is shown under that bar's chord input instead of in its own column

#### Scenario: One row of controls per note
- **WHEN** a bar lists several notes and drum hits while editing
- **THEN** each note or hit shows its controls in one compact wrapping row, with a short "Timing" disclosure whose accessible name still names the note

#### Scenario: Notes name their line
- **WHEN** a note comes from the full mix's lowest line
- **THEN** the review describes it as on the "lowest line", not as a "Source Pitched Line"
