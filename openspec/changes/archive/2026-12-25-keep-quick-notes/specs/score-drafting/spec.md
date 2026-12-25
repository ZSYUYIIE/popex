## ADDED Requirements

### Requirement: Quick notes of one voice are written
A sung line, a melody or a bass in which eighths would leave out several played notes SHALL be written in sixteenths, as long as sixteenths keep most of those notes and a sixteenth lasts at least 75 ms. Slides into a note SHALL NOT count, and a swinging recording SHALL stay in eighths.

#### Scenario: A person sings freely
- **WHEN** a singer sings runs of quick notes that do not land exactly on sixteenths, and eighths would leave out one note in five
- **THEN** the line is written in sixteenths and has those notes

#### Scenario: A fast solo
- **WHEN** a guitar plays sixteenths at 168 beats per minute
- **THEN** the melody is written in sixteenths

#### Scenario: One slide or two
- **WHEN** a line in eighths has a few short slides into its notes
- **THEN** it stays in eighths and the slides are left out

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v58 or earlier
- **THEN** it is marked out of date with the reason `quick-notes` and stays readable
