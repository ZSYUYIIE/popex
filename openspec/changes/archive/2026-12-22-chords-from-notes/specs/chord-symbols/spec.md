## REMOVED Requirements

### Requirement: Chords heard in the audio
**Reason**: Its rule that sevenths need separated stems no longer holds; the transcribed notes can name them too.
**Migration**: Replaced by "Chords heard in the audio and the notes".

## ADDED Requirements

### Requirement: Chords heard in the audio and the notes
The harmony step SHALL listen to the recording on every beat of the bar grid, from the separated accompaniment and bass when they sound and the harmonic part of the full mix otherwise, and SHALL weigh the transcribed notes as a second witness. It SHALL name major, minor, 7, maj7, m7 or no chord, each with a confidence, and leave weak segments unnamed.

#### Scenario: A clear progression
- **WHEN** a recording plays a clear progression of triads
- **THEN** the heard chords follow the progression, and drum-only or silent stretches get no chord

#### Scenario: A chord outside the key
- **WHEN** a borrowed chord's third is faint in the sound but present in the transcribed notes
- **THEN** the chord is written with that third, not with the key's

#### Scenario: Sevenths from the notes
- **WHEN** the transcribed notes other than the melody clearly hold a minor seventh through a chord
- **THEN** the chord is written with its seventh, also without separated stems

#### Scenario: Seventh only in the melody
- **WHEN** only the melody passes through a chord's seventh
- **THEN** no seventh is claimed
