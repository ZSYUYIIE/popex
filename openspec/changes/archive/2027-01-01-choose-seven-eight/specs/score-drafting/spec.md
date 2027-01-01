## ADDED Requirements

### Requirement: Choosing bars of five or seven eighths
The musician SHALL be able to choose 5/8 or 7/8 as the time signature of a recording. The draft SHALL then have bars of that many eighths, taken from the drums where they show such bars and otherwise from halves of the followed or tapped beats. A marked bar line or the first tap SHALL start a bar. Where too few beats are known, the draft SHALL say that the choice could not be written.

#### Scenario: A song without drums
- **WHEN** the musician chooses 7/8 for a song without drums whose quarters are followed
- **THEN** every bar holds seven eighths and the score, MusicXML and MIDI say 7/8

#### Scenario: Tapped beats
- **WHEN** 7/8 is chosen and the musician taps even quarters or eighths
- **THEN** the first tap starts a bar and each bar holds seven eighths

#### Scenario: Too few beats
- **WHEN** 5/8 or 7/8 is chosen and too few beats were found
- **THEN** the draft stays in quarters and tells the musician to tap every beat

#### Scenario: A tempo set for a song heard in 7/8
- **WHEN** a draft was written in 7/8 and the musician sets its tempo
- **THEN** 7/8 is kept as the choice
