## ADDED Requirements

### Requirement: One voice, one note at a time
The vocal, melody and bass lines of a draft SHALL never have two notes that sound together. A short slide into a note SHALL be left out, two played notes that round to one place SHALL be written next to each other where the line's grid has room, and otherwise the longer one SHALL stay. The draft SHALL say how many notes were left out, and the transcription SHALL keep them.

#### Scenario: A slide into a sung note
- **WHEN** a voice touches A for a tenth of a second before a long B, and both round to beat 3
- **THEN** the score has the B on beat 3 alone, and a review note counts the A

#### Scenario: Two quick notes
- **WHEN** two sung notes of a line written in eighths both round to beat 2 and the eighth before it is free
- **THEN** the first is written there and the second on beat 2

#### Scenario: Chords
- **WHEN** the accompaniment plays three notes together
- **THEN** they stay one chord
