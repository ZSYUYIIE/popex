## MODIFIED Requirements

### Requirement: Compact editing layout

While a musician edits a draft, the measure review SHALL keep each control beside what it changes. The review SHALL fit the page width on a desktop and on a phone, with or without editing, and SHALL remain a table for screen readers. Notes SHALL be named by the musical line they come from, not by internal source categories.

#### Scenario: Editing fits the panel
- **WHEN** the musician turns on "Edit in a table" on a 1280-pixel-wide screen
- **THEN** the measure table needs no sideways scrolling
- **AND** each bar's harmonic evidence is shown under that bar's chord input instead of in its own column

#### Scenario: On a phone
- **WHEN** the review is opened on a screen 390 pixels wide
- **THEN** each bar shows its number and chords, then its notes, then its drum hits below each other, each part with its name
- **AND** nothing is cut off and the table does not scroll sideways

#### Scenario: One row of controls per note
- **WHEN** a bar lists several notes and drum hits while editing
- **THEN** each note or hit shows its controls in one compact wrapping row, with a short "Timing" disclosure whose accessible name still names the note

#### Scenario: Notes name their line
- **WHEN** a note comes from the full mix's lowest line
- **THEN** the review describes it as on the "lowest line", not as a "Source Pitched Line"
