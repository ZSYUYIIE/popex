## MODIFIED Requirements

### Requirement: The musician can move the bar lines
For bars of quarter notes, the musician SHALL be able to move every bar line by whole beats when beat 1 is in the wrong place. Drafting again SHALL move all bars by the same beats, with the same beats per bar, hear the chords on the new bars, and record that the musician chose it. The choice SHALL keep pointing at the same moment of the recording when the tempo or time signature changes.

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

### Requirement: Bars follow a player who stretches time
When a recording has no usable drums, the draft SHALL find the start of every bar from the music around it, so that a beat the tracker lost or counted twice does not move the bars after it. A bar in which that happened SHALL be divided evenly into its beats, and the score SHALL record how many such bars there are and tell the musician. The bar start SHALL count as confirmed only when it is likely enough. A time signature, tempo or bar line the musician set SHALL be kept.

#### Scenario: A lost beat
- **WHEN** the tracker misses a beat in the middle of a piano piece in 4/4
- **THEN** the bars after it start on the right beats again, and a review note says that one bar was divided evenly

#### Scenario: Steady playing
- **WHEN** no beat was lost or counted twice, or the tracked beats lie in one even row
- **THEN** no bar is reported as slipped, and all bars are equally long

#### Scenario: A bar line the musician set
- **WHEN** the musician moved the bar lines before drafting
- **THEN** a bar starts at that moment and all other bars have moved by the same beats

#### Scenario: Older drafts are flagged
- **WHEN** a score of more than one bar, with notes of a recording without drums, was built by score-pipeline-v34 or earlier
- **THEN** it is marked out of date with the reason `free-bars` and stays readable
