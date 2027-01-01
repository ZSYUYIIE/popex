## ADDED Requirements

### Requirement: Drums that nobody seems to play in swing are left out
When a song swings and its drums were heard in the full mix, the draft SHALL leave out the kick, or the snare and toms, when none of their strokes is heard surely in the whole song. A review note SHALL say how many strokes were left out. The raw transcription SHALL keep them, and the other drums SHALL stay.

#### Scenario: A plucked bass
- **WHEN** a jazz piece has a ride cymbal and a pedal hi-hat, and the plucked bass is heard as 100 weak kicks
- **THEN** the score has no bass drum, and a review note names the 100 strokes

#### Scenario: A kick that is played
- **WHEN** the drummer plays the bass drum in swing and some strokes are heard surely
- **THEN** all its strokes stay, the weak ones too

#### Scenario: Nothing is left
- **WHEN** every drum stroke of a swinging song is left out
- **THEN** the score is built without a drum part
