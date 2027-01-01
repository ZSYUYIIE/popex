## ADDED Requirements

### Requirement: Thirty-second notes can be written
Notes and drum hits of a score that takes triplets SHALL also be added, moved, lengthened, typed and copied on eighths of a beat. The notation and the MusicXML SHALL write them as thirty-seconds. The draft itself SHALL NOT claim them.

#### Scenario: A fast run
- **WHEN** the musician chooses thirty-seconds as steps and writes eight notes on beat 1
- **THEN** the sheet has eight thirty-seconds under three beams

#### Scenario: Moving on in sixteenths
- **WHEN** a thirty-second is moved in steps of sixteenths
- **THEN** it goes to the next sixteenth and keeps its length

#### Scenario: Half the tempo
- **WHEN** the musician wrote a sixteenth and the song is then counted at half the tempo
- **THEN** the note stays at its moment in the recording, as a thirty-second

#### Scenario: A score in 6/8
- **WHEN** a correction asks for an eighth of a beat in a score in 6/8 or 12/8
- **THEN** it is refused with the reason and the score stays as it is
