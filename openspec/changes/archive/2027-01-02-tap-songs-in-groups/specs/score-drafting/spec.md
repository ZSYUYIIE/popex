## ADDED Requirements

### Requirement: Songs in eighths can be tapped in groups
Where the musician chose 7/8 or 5/8 for the song and tapped it unevenly, the draft SHALL read the taps in eighths, one to four for each tap, and SHALL start every bar where it was tapped. Even taps SHALL be read as quarters, or as eighths where they are faster than 200 a minute. The saved taps SHALL NOT change.

#### Scenario: Two, two and three
- **WHEN** 7/8 is chosen and every bar is tapped at its first, third and fifth eighth
- **THEN** every third tap starts a bar

#### Scenario: Even quarters
- **WHEN** the same song is tapped in even quarters
- **THEN** every tap is one quarter
