## ADDED Requirements

### Requirement: A late drummer does not shift the bars
In a song in 4/4 with drums, a bar with one beat less or more SHALL be written only where the music after it clearly speaks for the moved bar lines. Drums that enter during the song SHALL NOT be enough for it.

#### Scenario: The drums enter in bar 9
- **WHEN** a swing piece plays eight bars without drums and the drummer then enters
- **THEN** the bar lines go on every four beats

#### Scenario: A real bar of three
- **WHEN** one bar of a song in 4/4 has three beats and the song goes on clearly from there
- **THEN** that bar is written with three beats
