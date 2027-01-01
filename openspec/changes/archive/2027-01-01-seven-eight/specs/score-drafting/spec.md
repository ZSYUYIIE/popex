## ADDED Requirements

### Requirement: Songs in 7/8 and 5/8 get bars of eighths
Without a chosen time signature or tempo, a song with drums that repeats every five or seven beats and as clearly after half or a quarter of them SHALL be written with that shorter bar: in 5/4 or 7/4 when its pulses are at most 200 a minute, and in 5/8 or 7/8 otherwise. Its time signature SHALL be named so on the pages and in the exports, and a review note SHALL say why.

#### Scenario: A prog song in 7/8
- **WHEN** a song in 7/8 at 131 quarters a minute is drafted
- **THEN** each bar has seven eighths, and the score and its MusicXML file say 7/8

#### Scenario: A song in 7/4
- **WHEN** a song repeats every seven beats but not after three and a half
- **THEN** it is written in 7/4

#### Scenario: A song in 7/4 followed at half its speed
- **WHEN** a song in 7/4 at 157 is first followed at 79
- **THEN** it is written in 7/4 at 157

#### Scenario: The musician chose 7/4
- **WHEN** the musician chose 7/4 for a song in 7/8
- **THEN** two of its bars are written as one in 7/4

### Requirement: The bar lines of 7/8 and 5/8 move by eighths
When the bars of a score in 7/8 or 5/8 start in the wrong place, the musician SHALL be able to move them by any number of eighths within a bar.

#### Scenario: Two eighths late
- **WHEN** the musician counts beat 1 two eighths after the written bar lines and says so
- **THEN** the next draft starts its bars there and stays in 7/8
