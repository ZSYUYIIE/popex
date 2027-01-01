## ADDED Requirements

### Requirement: Passages far above the staff have an 8va line
Where at least three notes of a passage stand on the fourth ledger line above their staff or higher, the sheet and the MusicXML SHALL write the passage an octave lower under an 8va line. The pitches that the MusicXML and the MIDI file give, and the numbers of the TAB, SHALL stay the same.

#### Scenario: A high guitar solo
- **WHEN** a line runs up to C7 and back within two bars
- **THEN** the sheet shows an 8va line from its first to its last high note, and the notes under it stand within or near the staff

#### Scenario: One high note
- **WHEN** a melody near the staff has a single note on the fourth ledger line
- **THEN** it is written where it sounds, without a line

#### Scenario: One bar out of the passage
- **WHEN** the musician shows only a bar in the middle of such a passage
- **THEN** the line covers that bar, and its notes stand where they stand in the full score

#### Scenario: A high line for a flute
- **WHEN** such a passage is written for a flute
- **THEN** it has no 8va line, as in printed parts for wind instruments
