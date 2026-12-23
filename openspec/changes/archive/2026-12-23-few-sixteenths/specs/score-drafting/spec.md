## ADDED Requirements

### Requirement: A few sixteenths are written where they are played
A line with only a few sixteenths SHALL still show them when there are enough to be sure and they stand out from notes that fit neither eighths nor sixteenths. In such a line, a note SHALL end on an eighth unless another note of the line starts on the sixteenth where it stops.

#### Scenario: A dotted rhythm now and then
- **WHEN** a melody in eighths has a dotted eighth and a sixteenth in every fourth bar
- **THEN** each is written as a dotted eighth and a sixteenth

#### Scenario: Loosely timed notes
- **WHEN** many notes of a line fall between eighths and sixteenths and only a few on a sixteenth
- **THEN** the line stays on eighths

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v32 or earlier
- **THEN** it is marked out of date with the reason `few-sixteenths` and stays readable
