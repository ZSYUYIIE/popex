## ADDED Requirements

### Requirement: The melody of a mix goes on while its last note rings
Where a note of the likeliest tune still seems to sound when the next one begins, the melody line SHALL keep both, the earlier one ending where the next begins, unless the next one is doubtful. Notes struck together SHALL never both be in it.

#### Scenario: A voice in a hall
- **WHEN** a sung note rings through the next one, or a chord holds the same pitch
- **THEN** both notes are in the melody

#### Scenario: A soft note under a held one
- **WHEN** the accompaniment plays while the voice holds a long note
- **THEN** the long note stays whole

## MODIFIED Requirements

### Requirement: Overtones are not the melody
In a full mix without stems, a note struck together with a clearly stronger one on one of its harmonics SHALL not be taken for the top line for being the highest. A tune an octave or more above its accompaniment SHALL still be found. What is not picked SHALL stay among the chords, so nothing detected is dropped.

#### Scenario: Bright melody note
- **WHEN** a melody note sounds with a weaker overtone nineteen semitones above it
- **THEN** the top line has the melody note, and the overtone is among the chords

#### Scenario: A flute two octaves above a guitar
- **WHEN** a tune starts with the guitar's notes on one of their harmonics
- **THEN** its notes are in the melody
