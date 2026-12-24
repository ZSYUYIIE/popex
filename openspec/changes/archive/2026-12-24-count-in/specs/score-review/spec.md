## ADDED Requirements

### Requirement: The music can be counted in
The notation view SHALL offer to play clicks before the music starts, higher on the first beat of a bar, at the tempo of the bars that follow and the chosen speed. The music SHALL start on the beat after the last click. The view SHALL say which beat is counted and mark the bar that comes. The choice SHALL be kept in the browser, and SHALL be off until the musician makes it.

#### Scenario: Come in on bar 9
- **WHEN** the count is on, the speed is 75% and the musician presses bar 9 of a song in 4/4
- **THEN** four clicks sound at three quarters of the song's tempo, and bar 9 starts where a fifth would sound

#### Scenario: Two beats in a bar
- **WHEN** the song is in 6/8
- **THEN** two bars of two clicks each are counted

#### Scenario: Changed their mind
- **WHEN** the musician presses Stop during the count
- **THEN** the clicks end and the music does not start

#### Scenario: Round and round
- **WHEN** the shown bars repeat
- **THEN** only the first time is counted, and the bars follow each other without a gap
