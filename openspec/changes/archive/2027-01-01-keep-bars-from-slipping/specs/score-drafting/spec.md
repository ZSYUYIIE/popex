## ADDED Requirements

### Requirement: Accents against the bar do not move the bars
In music without drums, a few bars whose accents fall on another beat SHALL NOT move the bar lines there and back while the followed beats stay even. Where the accents stay on the other beat for the rest of the song, the bar lines SHALL follow them. Such doubtful bars SHALL lower how sure the bar start is said to be.

#### Scenario: A mazurka
- **WHEN** three of forty bars in 3/4 have their accents on the second beat
- **THEN** every bar has three followed beats

#### Scenario: A lost beat
- **WHEN** the accents move by a beat in the middle of a song and stay there
- **THEN** one bar takes up the difference and the later bar lines follow the accents
