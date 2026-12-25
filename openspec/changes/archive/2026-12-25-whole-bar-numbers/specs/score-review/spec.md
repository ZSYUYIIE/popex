## ADDED Requirements

### Requirement: Sections show their bar numbers whole
Every section in the strip of song sections SHALL be wide enough to show its first and last bar, however few bars it has. Beyond that, wider sections SHALL stand for longer ones. Where the strip does not fit the screen, it SHALL scroll by itself, and the page SHALL NOT.

#### Scenario: A short section in a long song
- **WHEN** a song of 81 bars has a section from bar 49 to bar 52
- **THEN** the section reads "49-52" in full, on a desktop and on a phone
