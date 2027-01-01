## ADDED Requirements

### Requirement: Followed beats survive moved bar lines
Moving the bar lines of a song without drums SHALL keep its followed beats. Where a bar would then start on a beat just before the recording, the draft SHALL leave out that beat only.

#### Scenario: A song that starts at once
- **WHEN** the first followed beat lies just before the recording and the musician moves the bar lines so that a bar starts on it
- **THEN** the other beats stay as followed and the bar lines lie where the musician put them
