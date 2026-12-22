## ADDED Requirements

### Requirement: Held notes stay whole
A held note whose pitch or loudness wavers SHALL be saved as one note in the vocal, bass and accompaniment stems and in the full mix's top and lowest lines. A pitch that is struck again SHALL start a new note.

#### Scenario: Vibrato
- **WHEN** a singer holds one pitch for two seconds with vibrato
- **THEN** one note is saved, not several short ones

#### Scenario: Repeated pitch
- **WHEN** the same pitch is sung or played three times in a row, each with its own attack
- **THEN** three notes are saved

#### Scenario: Older score
- **WHEN** a score with notes was built from `stem-notes-onset-v7` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept
