## ADDED Requirements

### Requirement: Sevenths are named as songs use them
Where notes are transcribed, whether a major or minor chord carries a minor or major seventh SHALL be judged from what the accompaniment plays over the whole chord, what sounds, how common the tone is in the song, and the same chord elsewhere in it, by weights learned from songs with known chords. Soft notes SHALL count. Probable echoes and tones that only the melody holds SHALL NOT. A doubtful seventh SHALL be left out.

#### Scenario: A major seventh in a full mix
- **WHEN** a guitar holds a Cmaj7 for two bars under a voice, without separated stems
- **THEN** the chord can be named `Cmaj7`

#### Scenario: The overtone of the third
- **WHEN** a plain C major chord rings and its major seventh is heard as a probable overtone
- **THEN** the chord is named `C`

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with chord symbols was built by score-pipeline-v55 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `learned-sevenths` and stays readable
