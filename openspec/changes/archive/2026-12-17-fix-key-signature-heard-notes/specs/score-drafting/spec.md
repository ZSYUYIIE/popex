## ADDED Requirements

### Requirement: Key signature follows the heard notes
The score's key signature SHALL use the notes the recording actually sounds. Two readings with the same tonal centre count as indistinguishable, and the usual one (Ionian, then Aeolian) is written, only when neither reading's own notes are heard above the transcription's background noise.

#### Scenario: The seventh degree is heard
- **WHEN** a song centred on G sounds F natural clearly and never F sharp
- **THEN** the score is written with no sharps or flats (G Mixolydian, the notes of C major), not with G major's F sharp

#### Scenario: The seventh degree is never heard
- **WHEN** a song centred on G sounds neither F nor F sharp above the background noise
- **THEN** the score is written as G Ionian, with one sharp

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with notes was built before this rule
- **THEN** it is flagged out of date with a reason that names the key signature, and it stays readable
