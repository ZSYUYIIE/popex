## ADDED Requirements

### Requirement: Notes that leak into a stem are left out
Where an instrument rests, notes that only leak from other instruments into its separated stem SHALL be left out, and the transcription SHALL say how many. A quiet passage that the instrument plays itself SHALL be kept. Notes heard in near silence, such as after the music ends, SHALL be left out as well.

#### Scenario: The singer rests
- **WHEN** the band plays on through a singer's rest and leaks faintly into the vocal stem
- **THEN** the vocal line has no notes in the rest, and a warning counts what was left out

#### Scenario: A quiet verse
- **WHEN** the singer carries a verse softly while the other stems are silent
- **THEN** its notes are kept

#### Scenario: Older score from stems
- **WHEN** a score from separated stems was built from `stem-notes-onset-v8` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept
