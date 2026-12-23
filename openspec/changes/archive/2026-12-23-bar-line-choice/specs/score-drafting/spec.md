## ADDED Requirements

### Requirement: The musician can move the bar lines
For bars of quarter notes, the musician SHALL be able to move every bar line by whole beats when beat 1 is in the wrong place. Drafting again SHALL start bars there, hear the chords on the new bars, and record that the musician chose it. The choice SHALL keep pointing at the same moment of the recording when the tempo or time signature changes.

#### Scenario: Half a bar off
- **WHEN** every bar starts on what the musician counts as beat 3 and they move the bar lines two beats later and draft again
- **THEN** every bar starts on beat 1, and the score says that the musician set the bar lines

#### Scenario: Back to detection
- **WHEN** the musician chooses to detect the bar lines again and drafts again
- **THEN** the bars start where the recording's evidence puts them

#### Scenario: No beat to follow
- **WHEN** the beat of the recording could not be followed
- **THEN** moving is refused with the advice to set the tempo first
