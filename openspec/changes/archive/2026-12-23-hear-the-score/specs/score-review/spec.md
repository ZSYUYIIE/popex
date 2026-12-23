## MODIFIED Requirements

### Requirement: Synchronized review
The recording page and the notation view SHALL play any bar or range of bars of the recording and mark the bar that is playing. The recording page SHALL also play the separated stems.

#### Scenario: Play a bar
- **WHEN** the musician plays bar 12 from the measure table
- **THEN** the recording plays from bar 12's saved start time, and bar 12 is marked as playing

## ADDED Requirements

### Requirement: The written notes can be heard
The recording page and the notation view SHALL play the written notes and drum hits of the score as it stands, alone or beside the recording, without a download or another program. They SHALL sound in the recording's own time, so that the same bar starts at the same moment in both. Playing them SHALL NOT change the score.

#### Scenario: Find a wrong note
- **WHEN** the musician plays bar 12 and changes from the recording to the written notes
- **THEN** the written notes go on from the same moment and stop at the end of bar 12

#### Scenario: Hear a correction
- **WHEN** a note is corrected while the written notes play
- **THEN** they go on with the corrected note

#### Scenario: Compare by ear
- **WHEN** the musician chooses the recording and the written notes together
- **THEN** the recording is mostly on the left and the written notes, about as loud, mostly on the right

#### Scenario: The recording speeds up
- **WHEN** the recording's bars get shorter towards the end
- **THEN** the written notes still start each bar together with the recording
