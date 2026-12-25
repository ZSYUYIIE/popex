## ADDED Requirements

### Requirement: Long recordings fit on an ordinary computer
A recording of any length that PopEx accepts SHALL be analysed and drafted in stretches where a step allows it, so that the time grows with the length of the recording and the memory stays within an ordinary computer's. Working in stretches SHALL NOT change what is heard.

#### Scenario: A long recording
- **WHEN** a recording of 24 minutes is added on a computer with 8 GB of memory
- **THEN** its draft is finished, and PopEx is not stopped for want of memory

#### Scenario: The same result
- **WHEN** a recording is read in stretches
- **THEN** its beats, tempo, key, tuning, notes and chords are the same as when it is read as a whole
