## MODIFIED Requirements

### Requirement: Synchronized review
The recording page and the notation view SHALL play any bar or range of bars of the recording, once or repeated, and mark the bar that is playing. The recording page SHALL also play the separated stems. What is shown SHALL stay with the music that plays, and SHALL give way when the musician looks at other bars or corrects something.

#### Scenario: Play a bar
- **WHEN** the musician plays bar 12 from the measure table
- **THEN** the recording plays from bar 12's saved start time, and bar 12 is marked as playing

#### Scenario: Play the bars shown
- **WHEN** bars 17 to 32 are shown on the recording page and the musician presses "Play these bars"
- **THEN** the recording plays from bar 17, the piano roll moves on with it, and it stops at the end of bar 32

#### Scenario: Repeat a hard bar
- **WHEN** "Repeat" is on while bar 12 plays
- **THEN** bar 12 starts again each time it ends

#### Scenario: Play on
- **WHEN** the musician lets the recording play past the last bar shown
- **THEN** the next bars are shown, with the playing bar marked

#### Scenario: Look elsewhere
- **WHEN** the musician chooses other bars, or has a correction open, while the recording plays
- **THEN** the bars shown stay as they are
