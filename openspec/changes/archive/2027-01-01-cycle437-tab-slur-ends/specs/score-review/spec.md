## ADDED Requirements

### Requirement: A join between two notes has both ends
The MusicXML SHALL hold a hammer-on, pull-off, slide or slur on a staff only when both of its notes stand on that staff.

#### Scenario: A grace note that the TAB leaves out
- **WHEN** a bass note is hammered on to a grace note, and no string reaches the note that the grace note leads to
- **THEN** the staff shows the join, and the TAB shows neither end of it
