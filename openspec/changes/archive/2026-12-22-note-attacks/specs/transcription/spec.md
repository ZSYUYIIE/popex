## ADDED Requirements

### Requirement: Notes start where they are struck
Every pitched note SHALL start at the moment its own pitch is struck in the audio, looked for near the start the note model reports. Where no attack can be heard, the reported start SHALL stay.

#### Scenario: Late or early start
- **WHEN** the model reports a plucked bass note 80 ms late
- **THEN** the saved note starts within 25 ms of the pluck

#### Scenario: Another instrument is struck
- **WHEN** another instrument plays a different pitch while a note is held
- **THEN** the held note's start does not move to it

#### Scenario: Older score
- **WHEN** a score with notes was built from `stem-notes-onset-v6` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept

### Requirement: Overtones are not the melody
In a full mix without stems, a note struck together with a clearly stronger one on one of its harmonics SHALL not be taken for the top line. It SHALL stay among the chords, so nothing detected is dropped.

#### Scenario: Bright melody note
- **WHEN** a melody note sounds with a weaker overtone nineteen semitones above it
- **THEN** the top line has the melody note, and the overtone is among the chords
