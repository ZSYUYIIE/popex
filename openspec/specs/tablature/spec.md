# tablature Specification

## Purpose

Suggests playable guitar and bass fingerings as a layer separate from pitch, so that fretted players can read tablature beside standard notation.

## Requirements

### Requirement: Bass tablature by default
The score SHALL finger the separated bass line, or the full mix's lowest line when there are no stems, as bass tablature in standard tuning, and say which line it fingered.

#### Scenario: Recording without stems
- **WHEN** a recording without stems is drafted
- **THEN** bass tablature fingers the full mix's lowest line and the score says so

### Requirement: Guitar tablature only by choice
Guitar tablature SHALL be written only for a line the musician chooses, labelled as a fingering suggestion, never as a detected guitar part.

#### Scenario: Choose a guitar line
- **WHEN** the musician chooses the accompaniment line for guitar and drafts again
- **THEN** that line gets a standard staff and a TAB staff, with every note appearing once in the score

### Requirement: Honest fingering
Notes outside the instrument's range or without a playable position SHALL be marked `out_of_range` or `unplayable`, never dropped or transposed.

#### Scenario: Note below the bass range
- **WHEN** a bass-line note is below the instrument's lowest string
- **THEN** it keeps its pitch and is marked outside the range
