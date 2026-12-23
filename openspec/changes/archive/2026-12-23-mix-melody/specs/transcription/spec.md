## ADDED Requirements

### Requirement: The melody of a full mix is the likeliest tune
Without separated stems, the melody line SHALL hold the notes that are together the likeliest tune, judged by loudness, length, attack, register and movement, and not simply the highest ones. Where too few notes are heard to compare, it SHALL keep the highest. Notes that are not picked SHALL stay among the chords.

#### Scenario: A voice under a busy piano
- **WHEN** a song has a held voice and a softer piano that also plays above it
- **THEN** the melody line has the voice, and the piano's notes are among the chords

#### Scenario: Only a few notes
- **WHEN** a recording has fewer than 24 notes that could be the melody
- **THEN** the highest note at each moment is the melody

#### Scenario: Older drafts are flagged
- **WHEN** a score of a full mix was built from `stem-notes-onset-v10` or earlier
- **THEN** it is marked out of date with the reason `mix-melody` and stays readable
