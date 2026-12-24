## ADDED Requirements

### Requirement: Chords settle a key signature the notes leave open
Where the heard notes fit several key signatures about equally well, the score SHALL be written with the one among them that holds most of the tones of the heard chords. The chords SHALL NOT choose a signature that the notes make unlikely.

#### Scenario: A tune on five notes
- **WHEN** a song uses only F, G, A, C and D, and its chords are F, B flat and C
- **THEN** it is written with one flat

#### Scenario: A borrowed dominant
- **WHEN** a song in D minor uses the notes of its scale and has A major chords
- **THEN** it keeps one flat, although A major has a C sharp

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with chord symbols was built by score-pipeline-v46 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `chord-signature` and stays readable
