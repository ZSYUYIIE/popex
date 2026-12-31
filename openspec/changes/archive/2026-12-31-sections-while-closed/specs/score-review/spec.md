## MODIFIED Requirements

### Requirement: The musician says where sections start
The musician SHALL be able to move the start of a section, join a section to the one before it and start a new one at any bar, also in a song without sections. These SHALL be corrections beside the found sections that undo takes back, and changes saved together SHALL be one step. A new section SHALL keep the letter of the bars it was cut from, since nobody compared them. Instruments SHALL only be named where they were measured for most of the bars.

#### Scenario: A start that is a bar off
- **WHEN** the musician sets the first bar of "Verse" from 9 to 10 and saves
- **THEN** the section before it lasts through bar 9, the rehearsal mark stands at bar 10, and one "Undo" brings bar 9 back

#### Scenario: A short song
- **WHEN** a song of 8 bars has no sections and the musician starts "Chorus" at bar 5
- **THEN** it has two sections, and the notation, the MusicXML and the MIDI file mark them

#### Scenario: Bars counted anew
- **WHEN** the song is drafted again and its bars are numbered differently
- **THEN** a start the musician set stays at its moment in the recording

#### Scenario: Starts out of order
- **WHEN** a section would start at or before the one in front of it
- **THEN** nothing is saved and the page says why

#### Scenario: The review is closed
- **WHEN** the musician names or starts a section under the song's strip without opening "Review and correct"
- **THEN** it is saved like any other correction
