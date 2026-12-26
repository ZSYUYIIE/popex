## ADDED Requirements

### Requirement: A split chord stays a chord
Where a chord has to be written in several tied pieces, as when it is held into or out of a triplet, every piece in the MusicXML SHALL hold all its notes with one length, and each note SHALL be tied to itself in the next piece.

#### Scenario: A chord held into a triplet
- **WHEN** a chord of three notes sounds from beat 1 to the last third of beat 2, where another note completes the triplet
- **THEN** the file holds the three notes for beat 1 and again for two thirds of beat 2, tied, and no note twice in a chord

#### Scenario: Read by a notation program
- **WHEN** MuseScore opens the downloaded MusicXML
- **THEN** every written note and drum hit is there at its place and pitch, and no other
