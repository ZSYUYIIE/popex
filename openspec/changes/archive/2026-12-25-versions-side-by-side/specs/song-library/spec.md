## MODIFIED Requirements

### Requirement: Versions are never merged
Each version's analysis, transcription and score SHALL stay separate, and a comparison SHALL be built from each version's own artifacts.

#### Scenario: Compare two versions
- **WHEN** the musician compares a studio and a live version
- **THEN** the comparison lists each version's tempo, key, meter, bars, chords unique to it and section sequence, without merging their parts

#### Scenario: Only one version is drafted
- **WHEN** the other versions have no draft yet
- **THEN** the comparison says that there is no other draft to compare its chords with, and calls none of them special

## ADDED Requirements

### Requirement: Versions stand side by side on every screen
The comparison SHALL show at least two versions beside each other from a width of 320 pixels on, with what is compared readable at once. Further versions SHALL be reached by scrolling the table alone. It SHALL remain a table with named rows and columns for screen readers, in a musician's words.

#### Scenario: Two versions on a phone
- **WHEN** the musician compares two versions on a screen 390 pixels wide
- **THEN** the tempo, key and chords of both stand beside each other without scrolling sideways
