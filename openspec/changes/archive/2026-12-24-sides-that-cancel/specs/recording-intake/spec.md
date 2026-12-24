## ADDED Requirements

### Requirement: Sides that cancel each other are heard
When the two sides of a stereo recording cancel each other, PopEx SHALL turn one of them around in its working copy before listening. The uploaded file SHALL NOT change, and a recording whose sides do not cancel SHALL be used as it is.

#### Scenario: One side upside down
- **WHEN** a song is uploaded whose right side is its left side upside down
- **THEN** it gets the same score as the ordinary recording of that song

#### Scenario: Music on one side only
- **WHEN** one side of the recording is silent
- **THEN** the working copy stays as it was
