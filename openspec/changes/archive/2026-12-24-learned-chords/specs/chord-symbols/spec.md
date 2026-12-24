## ADDED Requirements

### Requirement: The chords are weighed as songs use them
Where notes are transcribed, the chance of every chord on every beat SHALL come from what sounds in the middle and in the bass and from the notes of the accompaniment, the melody and the bass, weighed as learned from songs with known chords, together with the comparison of shapes. The usual order of chords and the place in the bar SHALL count. The weights SHALL be the same for all twelve roots. The confidence of a chord SHALL be the chance that its root is right.

#### Scenario: The bass walks down under the chords
- **WHEN** the notes above the bass clearly hold another chord than one on the bass note
- **THEN** that chord is written, not one named after the bass

#### Scenario: Another key
- **WHEN** the same song is played a semitone higher
- **THEN** the chords are the same, a semitone higher

#### Scenario: A doubtful chord
- **WHEN** a chord is shown with 60%
- **THEN** its root is right about six times in ten
