## MODIFIED Requirements

### Requirement: Doubtful notes are those that may not have been played
The draft SHALL mark a note as doubtful when it is not sure that it was played, and not because it was heard softly. The transcription SHALL keep the chance of every judged note. A note that a musician corrects SHALL lose its mark. Where a line is not judged, notes that were heard faintly SHALL be marked. Each line SHALL have its own limit, set where about one note in four is not as it was played.

#### Scenario: A soft note of a chord
- **WHEN** an inner note of a chord is soft and is probably played
- **THEN** it is not marked

#### Scenario: A loud overtone
- **WHEN** a note is loud and may be an overtone of the note an octave below
- **THEN** it is marked as doubtful in the piano roll and in the table, and the review says how many such notes there are

#### Scenario: A likely note of the tune
- **WHEN** a note of the melody or the bass of a mix has a chance that is low for a chord note, but most notes of that line with this chance are right
- **THEN** it is not marked

#### Scenario: The musician corrects a doubtful note
- **WHEN** the pitch, the time or the line of a doubtful note is changed
- **THEN** its mark is gone, and "Undo" brings it back

#### Scenario: A score from before
- **WHEN** a score was drafted when every faint note was marked
- **THEN** it keeps its marks, is out of date, and says that drafting again shows which notes really are doubtful
