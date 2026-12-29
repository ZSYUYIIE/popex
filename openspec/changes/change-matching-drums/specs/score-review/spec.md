## ADDED Requirements

### Requirement: Correct matching drum voices together
The roll SHALL let the musician review notated hits with the chosen voice at the same local beat in the displayed bars of this recording. It SHALL initially select only the chosen hit, offer playback for each bar when available and require explicit selection and application of a new voice.

#### Scenario: An open hi-hat in a repeating groove
- **WHEN** the drummer chooses a cymbal on beat 2.5, selects the matching hit in another displayed bar and applies open hi-hat
- **THEN** only the two selected hits change in the corrected score and exports, one undo restores both and the original prediction stays unchanged

#### Scenario: Not the same place
- **WHEN** a hit has another voice or beat, is collapsed or lies outside the displayed bars
- **THEN** it is absent from the choices even if its bar sounds similar

#### Scenario: Invalid group
- **WHEN** a drum group repeats a target, names a missing hit, mixes operation types or destination voices, or uses an old revision
- **THEN** the whole request is rejected without recording a partial edit
