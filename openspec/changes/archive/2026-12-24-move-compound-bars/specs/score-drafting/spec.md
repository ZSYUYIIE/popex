## MODIFIED Requirements

### Requirement: The musician can move the bar lines
The musician SHALL be able to move every bar line by whole beats when beat 1 is in the wrong place; in 6/8 and 12/8 a beat is three eighths. Drafting again SHALL move all bars by the same beats, with the same beats per bar, hear the chords on the new bars, and record that the musician chose it. The choice SHALL keep pointing at the same moment of the recording when the tempo or time signature changes.

#### Scenario: Half a bar off
- **WHEN** every bar starts on what the musician counts as beat 3 and they move the bar lines two beats later and draft again
- **THEN** every bar starts on beat 1, and the score says that the musician set the bar lines

#### Scenario: Music without drums
- **WHEN** the musician moves the bar lines of a song without drums by one beat, against what its notes suggest
- **THEN** every bar after the next draft is one beat later, as long as before, and no bar goes back

#### Scenario: Older drafts are flagged
- **WHEN** a score without drums whose bar lines were moved was built by score-pipeline-v42 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `moved-bars` and stays readable

#### Scenario: Back to detection
- **WHEN** the musician chooses to detect the bar lines again and drafts again
- **THEN** the bars start where the recording's evidence puts them

#### Scenario: No beat to follow
- **WHEN** the beat of the recording could not be followed
- **THEN** moving is refused with the advice to set the tempo first

#### Scenario: A ballad in 12/8 that starts half a bar late
- **WHEN** every bar of a 12/8 score starts on what the musician counts as 7 and they move the bar lines six eighths later and draft again
- **THEN** every bar starts on 1, and the score stays in 12/8
