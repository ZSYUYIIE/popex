## ADDED Requirements

### Requirement: Grace notes
The musician SHALL be able to mark a note as a grace note of a plain note of its line that starts with it or at most half a beat later. The notation and the MusicXML SHALL write it without a length before that note, on both staves of a part with a TAB, and SHALL give its place to its neighbours. The saved score and the MIDI file SHALL keep it as it was played. The draft SHALL NOT contain any of its own.

#### Scenario: A hammered grace note
- **WHEN** a guitarist marks a sixteenth before beat 2 as a grace note with a hammer-on
- **THEN** it stands small before the note on beat 2 on the staff and the TAB, and the note before it lasts until beat 2

#### Scenario: The other note goes
- **WHEN** the note that a grace note leads to is deleted
- **THEN** the grace note is written with its own length again
