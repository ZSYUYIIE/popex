## ADDED Requirements

### Requirement: A melody keeps notes that ring into the next
When vocals or bass are reduced to one line, a note that still sounds when the next one of the line begins SHALL keep both notes, with the earlier one ending where the next begins. A note that sounds inside a longer and stronger one, such as an overtone, SHALL be left out.

#### Scenario: Legato singing
- **WHEN** each sung note rings up to 300 ms into the next
- **THEN** every note of the phrase is in the line, none overlapping

#### Scenario: Overtone of a long bass note
- **WHEN** a faint octave begins inside a long bass note and fades after it
- **THEN** only the bass note is in the line

#### Scenario: Older score from stems
- **WHEN** a score from separated stems was built from `stem-notes-onset-v5` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept
