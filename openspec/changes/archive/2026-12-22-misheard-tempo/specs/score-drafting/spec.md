## ADDED Requirements

### Requirement: A tempo the drums contradict is not kept
When the snare repeats nowhere at the tracked tempo and many notes fall on thirds of its beat, the score SHALL follow the beat again at a related tempo where the snare does repeat, for bars and chords alike, and SHALL say which tempo it left and which it follows. Without such a tempo the tracked beats SHALL stay. A tempo or 6/8 the musician chose SHALL come first.

#### Scenario: Syncopated funk
- **WHEN** a song at 100 beats per minute with a steady backbeat was tracked at 134
- **THEN** the bars follow 100 beats per minute, and a warning names both tempos

#### Scenario: Swing
- **WHEN** notes fall on thirds of the beat but the snare keeps its backbeat
- **THEN** the tracked tempo stays
