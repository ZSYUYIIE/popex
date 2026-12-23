## ADDED Requirements

### Requirement: Echoes are told from played notes
In a full mix, the transcription SHALL judge every note that is neither melody nor lowest line: struck where it is, or probably an overtone or an echo of another note. A held note that is only heard again SHALL go on as one note. Any other echo SHALL be kept in the transcription with its evidence and marked.

#### Scenario: A drum hit during a held chord
- **WHEN** a chord is held and a drum makes its notes seem to start again
- **THEN** the chord's notes are one held note each

#### Scenario: The overtone of a bass note
- **WHEN** a loud bass note makes the octave or the twelfth above it sound
- **THEN** that note is in the transcription, marked as a probable overtone

#### Scenario: Few notes
- **WHEN** a recording has fewer notes than can be compared
- **THEN** nothing is marked
