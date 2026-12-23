## ADDED Requirements

### Requirement: Versions show the tempo of their score
The library and the comparison SHALL show the tempo a version's score is written in, counted in the beats of its time signature. A version without a score SHALL show the first estimate and mark it as one.

#### Scenario: The score settled on another tempo
- **WHEN** the analysis estimated 160 and the score is written at 80
- **THEN** the library and the comparison show 80

#### Scenario: No score yet
- **WHEN** a recording is analysed but not drafted
- **THEN** its tempo is shown as "about 101 BPM"

#### Scenario: Scores saved earlier
- **WHEN** the app starts with a score saved before its tempo was recorded
- **THEN** the tempo is read from the score, and the recording does not count as changed
