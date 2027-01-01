## ADDED Requirements

### Requirement: Techniques in the MusicXML file
The system SHALL write the musician's playing techniques into the MusicXML file as its technical marks, each once per note even when the note is split into tied ones, and SHALL leave the MIDI file unchanged by them.

#### Scenario: A tapped note held over a beat
- **WHEN** a tapped note is written as several tied notes and hammered on to the next
- **THEN** the tap stands at the first of them and the hammer-on starts at the last
