## ADDED Requirements

### Requirement: A line is copied to other bars
With a note chosen on the piano roll, the page SHALL offer to copy the notes of its line in that bar, or in two or four bars from there, to a range of bars that the musician names. In each of those bars the line SHALL then have the same notes, with their strings and frets, and the other lines SHALL stay as they are. The copy SHALL be one step for undo and redo, and each bar of it SHALL stay with its moment in the recording when the score is drafted again.

#### Scenario: A bass riff for a whole verse
- **WHEN** the musician chooses a bass note in bar 1 and copies one bar to bars 2 to 16
- **THEN** the bass of bars 2 to 16 has the notes and the tablature of bar 1 in the notation and in every download, and one "Undo" brings back what was there before

#### Scenario: A bar of rest in a phrase
- **WHEN** four bars are copied and the line rests in the last of them
- **THEN** the line rests in every fourth bar of the range too

#### Scenario: Notes that were heard rightly
- **WHEN** a bar already has some of the copied notes
- **THEN** those keep their recorded time and confidence and are not doubtful any more, and only the missing ones are marked as added by the musician

#### Scenario: The string is taken
- **WHEN** a note of another line still sounds on the string of a copied note
- **THEN** the copied note is fingered on a free string

#### Scenario: Bars that are not there
- **WHEN** the musician names a bar after the last one
- **THEN** nothing is changed and the page says so
