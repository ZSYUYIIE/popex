## ADDED Requirements

### Requirement: A low voice alone is not a bass
A recording of one voice or instrument alone SHALL be written as a bass only when its middle note lies below E3 and it goes below E2. Otherwise it SHALL be written as a melody, in a clef that fits its range. One wrong low note SHALL NOT make a voice a bass.

#### Scenario: A man sings alone
- **WHEN** a man sings a tune between A2 and G sharp 3 without accompaniment
- **THEN** the score has a melody part, without bass tablature

#### Scenario: A bass guitar alone
- **WHEN** a bass guitar plays a line that goes down to A1
- **THEN** the score has a bass part with tablature

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes but neither drums nor chord symbols was built from `stem-notes-onset-v33` or earlier
- **THEN** it is marked out of date with the reason `low-voice` and stays readable
