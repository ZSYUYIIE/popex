## MODIFIED Requirements

### Requirement: The notes tell 6/8 from 3/4
Where a song is counted in bars of three quarter beats and no drums say otherwise, the score SHALL be written in 6/8 when where its notes and low notes start and where its harmony moves fit two groups of three eighths better than three groups of two. Bars that start an eighth beside the tracked beat SHALL be moved there. Where both fit nearly as well, a review note SHALL name the other time signature. What the musician chose, tapped or set SHALL decide.

#### Scenario: Broken chords on the piano
- **WHEN** a piano plays a low note on the first and fourth eighth and chord notes on the others, without drums
- **THEN** the score is in 6/8

#### Scenario: Every eighth is played
- **WHEN** a low note sounds on beat 1 only, a broken chord fills all six eighths, and the tune moves in groups of three
- **THEN** the score is in 6/8

#### Scenario: A flowing waltz
- **WHEN** a waltz has its low note on beat 1 and even eighths above it
- **THEN** the score stays in 3/4, also when its bass alone would suggest 6/8

#### Scenario: A close decision
- **WHEN** 3/4 and 6/8 are within a factor of two
- **THEN** the review notes name the other one and the setting that changes it

#### Scenario: A score from before
- **WHEN** a musician opens a score in 3/4 without drums that was drafted before the harmony was asked
- **THEN** it is marked out of date with the reason `note-metre` and stays readable
