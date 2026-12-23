## ADDED Requirements

### Requirement: Faint overtones kept out of the accompaniment notation
The accompaniment reading reduction of a full mix SHALL leave out a note that is probably an overtone: C6 or higher, below 0.4 confidence, above the melody, and an octave, an octave and a fifth, two octaves or a further overtone's distance over a note that sounds. When the song has as many confident notes that high, such notes SHALL stay. The score data and MIDI SHALL keep the note, and the review warnings SHALL count such notes.

#### Scenario: A lone note on five ledger lines
- **WHEN** a pop song's accompaniment has an E6 at 0.3 confidence, two octaves over a sounding E4 and above the melody
- **THEN** the accompaniment notation does not show it
- **AND** the MIDI and the score data still contain it, and a warning counts it

#### Scenario: A piano piece in the high register
- **WHEN** a piece has as many confident notes from C6 up as faint ones
- **THEN** the notation keeps them all
