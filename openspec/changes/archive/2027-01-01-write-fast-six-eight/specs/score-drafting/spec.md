## ADDED Requirements

### Requirement: Fast songs in 6/8 without drums
Where the dotted quarters of a song without drums are followed and its eighths are faster than 300 a minute, the draft SHALL take the eighths from thirds of the followed beats and write bars of 6/8 at the song's own speed. Notes on both thirds of the beat SHALL be needed for it, so that a shuffle stays in 4/4.

#### Scenario: A presto
- **WHEN** a song in 6/8 without drums has 110 dotted quarters a minute and notes on all its eighths
- **THEN** the draft is in 6/8 with a bar for every two of those beats

#### Scenario: A fast shuffle
- **WHEN** a song without drums at 110 beats a minute plays only the last third between its beats
- **THEN** the draft stays in 4/4
