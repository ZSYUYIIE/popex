## ADDED Requirements

### Requirement: Notes can be moved between lines
While editing, the musician SHALL be able to move a note to another line of the score with one choice. The note SHALL keep its pitch, time and evidence. In a line with tablature it SHALL be fingered on a string that is not sounding then, or be marked as unplayable or out of reach. The move SHALL be undoable, and the note SHALL say which line it was in.

#### Scenario: A melody note among the chords
- **WHEN** a note of the tune is written in the chord notes and the musician chooses the melody for it
- **THEN** the notation, MusicXML and MIDI show it in the melody at the same time and pitch, and undo brings it back

#### Scenario: Into the bass line
- **WHEN** a note is moved to a bass line with tablature while another bass note is held
- **THEN** it gets a string that is free, or is marked when there is none
