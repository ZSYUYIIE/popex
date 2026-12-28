## ADDED Requirements

### Requirement: Low voices are heard in a full mix
The melody of a full mix SHALL be looked for down to G2, and how a tune is told from its accompaniment SHALL be learned from low voices as well as from high ones. A note SHALL never be written in the melody and in the lowest line at once. Where too few notes are heard to tell a tune, the highest note from G3 on SHALL be taken for it.

#### Scenario: A baritone
- **WHEN** the tune is sung around G3 and goes down to D3, below the chords of the accompaniment
- **THEN** the melody line has the voice, and the chords stay in the accompaniment

#### Scenario: A voice near the bass
- **WHEN** the lowest line plays a note that a low voice could sing
- **THEN** the note is in the lowest line only

#### Scenario: A second tune in the accompaniment
- **WHEN** an instrument plays a tune of its own below the voice
- **THEN** each note is judged again by those that already look like the tune, twice, so that the song settles on one of the two

#### Scenario: A high voice
- **WHEN** the tune lies above the accompaniment
- **THEN** the melody is found as before
