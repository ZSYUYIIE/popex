## ADDED Requirements

### Requirement: The start page opens on the latest score
Once a recording has a draft score, the top of the start page SHALL name the latest one with its key, tempo, time signature and length, and SHALL offer to open its notation and to review it. Without a score the page SHALL introduce PopEx. The links to the parts of the page SHALL be available at every width.

#### Scenario: Coming back
- **WHEN** a musician opens PopEx after drafting a song
- **THEN** the title of that song and "Open notation" are at the top without scrolling

#### Scenario: On a phone
- **WHEN** the page is opened on a narrow screen
- **THEN** the links to add, recordings, library and how it works are shown and are at least 44 pixels high

#### Scenario: Two chords in a bar
- **WHEN** versions of a song are compared
- **THEN** both chords of a bar with two chords are counted
