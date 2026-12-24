## ADDED Requirements

### Requirement: Scores heard less well say so
A score with notes of a full mix whose transcription is from `stem-notes-onset-v25` or earlier SHALL be marked out of date with the reason `full-lines`, unless an older reason applies, and SHALL say that a new draft hears more of the melody, the bass and the chords. Drafting again SHALL hear the recording anew and carry corrections over. Scores from separated stems SHALL not be marked for this.

#### Scenario: A score from last week
- **WHEN** a musician opens a score of a full mix that was drafted before the bass was found as the likeliest line
- **THEN** it is readable as before, says what a new draft brings, and offers it

#### Scenario: Drafting it again
- **WHEN** they draft it again
- **THEN** the notes are heard anew, their corrections are kept where the note is still there, and the mark is gone
