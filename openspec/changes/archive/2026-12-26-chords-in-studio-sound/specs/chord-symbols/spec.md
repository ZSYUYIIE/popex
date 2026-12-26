## ADDED Requirements

### Requirement: A note counts for the chords as it was probably played
For naming chords, a transcribed note SHALL count by its chance of having been played, where that is known, also a soft one.

#### Scenario: An echo in a finished recording
- **WHEN** a note outside the chord is loud in the transcription but was probably not played
- **THEN** it hardly counts for the chord

#### Scenario: Notes without a chance
- **WHEN** the notes come from a source that gives no chance
- **THEN** each counts by its confidence, and soft notes do not count
