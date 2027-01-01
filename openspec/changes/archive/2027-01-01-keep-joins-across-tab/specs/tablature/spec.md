## ADDED Requirements
### Requirement: Joined notes follow the strings
When a line gets or loses a tablature after the musician wrote how its notes are played, the system SHALL keep every sign that still fits. A slur SHALL become a hammer-on or pull-off where another fret follows on the same string, and a hammer-on or pull-off SHALL become a slur without strings. What does not fit SHALL be left out of the score without losing the other sign of the note, and the saved correction SHALL stay unchanged.

#### Scenario: A slurred melody gets a guitar TAB
- **WHEN** the musician slurs an accented note of the melody and then chooses a guitar TAB for it
- **THEN** the note keeps its accent, and is joined by a hammer-on or pull-off if the next note is on the same string

#### Scenario: Nothing fits
- **WHEN** a correction only says that a note is tapped and the line has no TAB any more
- **THEN** the correction is listed as not applicable with its reason
