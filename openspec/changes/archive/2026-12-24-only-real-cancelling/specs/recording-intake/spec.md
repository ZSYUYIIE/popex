## MODIFIED Requirements

### Requirement: Sides that cancel each other are heard
When one side of a stereo recording is upside down, PopEx SHALL turn it around in its working copy before listening. The low registers tell: they SHALL cancel, and no register that is heard SHALL stand clearly in the middle. The uploaded file SHALL NOT change, and any other recording SHALL be used as it is.

#### Scenario: One side upside down
- **WHEN** a song is uploaded whose right side is its left side upside down
- **THEN** it gets the same score as the ordinary recording of that song

#### Scenario: Music on one side only
- **WHEN** one side of the recording is silent
- **THEN** the working copy stays as it was

#### Scenario: A synthesizer that cancels by itself
- **WHEN** the loudest instrument of a song cancels between the sides, and bass and drums stand in the middle
- **THEN** the working copy stays as it was
