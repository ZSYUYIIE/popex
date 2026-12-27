## ADDED Requirements

### Requirement: What the tune was in one verse counts in the next
In a full mix, PopEx SHALL look for passages of the recording that sound alike and SHALL let what stands at the same place there, and whether it looked like the tune, count for whether a note belongs to the tune. It SHALL NOT add a note that was not heard, and SHALL NOT ask another recording. Notes that are not in the tune SHALL stay in the chord line.

#### Scenario: Covered for a moment
- **WHEN** a note of the tune is covered in the second verse and is plain at the same place of the first and the third
- **THEN** the note is in the melody of the second verse too

#### Scenario: Accompaniment that stands out once
- **WHEN** a piano note looks like the tune in one chorus and like accompaniment in the others
- **THEN** it is more likely written in the chord line

#### Scenario: Nothing comes again
- **WHEN** no passage of a recording is like another
- **THEN** the tune is chosen by the sound of the notes and by the notes around them

#### Scenario: Not played by a machine
- **WHEN** a verse is played a little slower than the one before, with notes a little early or late
- **THEN** it still counts as the same music
