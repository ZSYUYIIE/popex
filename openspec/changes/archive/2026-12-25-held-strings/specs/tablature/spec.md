## ADDED Requirements

### Requirement: Held notes keep their strings
A later note SHALL be fingered on another string than a note that is still held, where another string can play it without a long move of the hand. Striking the same note again on its string SHALL stay as it is.

#### Scenario: A melody note over a ringing open string
- **WHEN** a guitar line holds the open G string for two beats and plays A3 one beat after it
- **THEN** the A3 is fingered on another string, so the G keeps ringing

#### Scenario: The note has ended
- **WHEN** the G ends where the A3 starts
- **THEN** the A3 is fingered on the G string at fret 2
