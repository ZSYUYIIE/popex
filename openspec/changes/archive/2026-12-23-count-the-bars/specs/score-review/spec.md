## ADDED Requirements

### Requirement: The bars can be counted aloud
The recording page and the notation view SHALL play the recording with a click on every beat of the score, higher on the first beat of each bar and loud enough to be heard through the music, so that the musician hears whether the bars are right.

#### Scenario: Bars that slip
- **WHEN** the bars of a score are two beats off after bar 40 and the musician plays bars 38 to 43 with the count
- **THEN** the high click falls on beat 1 of the music up to bar 40 and on beat 3 after it

#### Scenario: A shorter bar
- **WHEN** bar 12 has two beats
- **THEN** it gets one high and one low click, and the next high click starts bar 13

#### Scenario: 6/8
- **WHEN** a score is in 6/8
- **THEN** every bar gets two clicks, on its dotted quarters

#### Scenario: A recording that opens inside a bar
- **WHEN** the recording starts on beat 3 of bar 1
- **THEN** beats 3 and 4 are as long as the beats of bar 2
