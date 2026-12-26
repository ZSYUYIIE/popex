## ADDED Requirements

### Requirement: A bar in the notation leads to its correction
The notation page SHALL offer to correct the bar that plays, stands paused or is chosen. This SHALL open the review of the same recording at that bar, mark the bar in the piano roll in a way that does not rest on colour alone, and give the piano roll the focus. Without a chosen bar the first bar shown SHALL be meant.

#### Scenario: A wrong note is heard
- **WHEN** the musician hears a wrong note in bar 23 of the notation and chooses to correct it
- **THEN** the review of this recording opens with the bars around bar 23, and bar 23 is marked in the piano roll

#### Scenario: An older recording
- **WHEN** the recording is not among those shown in full on the start page
- **THEN** it is opened all the same

#### Scenario: The recording is gone
- **WHEN** the link names a recording or a bar that no longer exists
- **THEN** the start page says so and stays usable
