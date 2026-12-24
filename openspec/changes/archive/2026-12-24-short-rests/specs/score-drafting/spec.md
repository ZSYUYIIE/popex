## ADDED Requirements

### Requirement: A player's short gap is not written as a rest
In a line written on sixteenths, a note SHALL last until the next note of its line starts where only a sixteenth lies between them, unless that sixteenth starts on a beat or lies in a triplet beat. A note held a sixteenth past a beat, before a rest, SHALL end on the beat. Longer rests SHALL be written. The times that were heard SHALL NOT change.

#### Scenario: Detached eighths
- **WHEN** a line on sixteenths has notes on every eighth, each held for half of it
- **THEN** they are written as eighths without rests between them, except where the gap starts on a beat

#### Scenario: Let go a little late
- **WHEN** a note starts before beat 2, is held a sixteenth past it, and the next note of its line comes on beat 3
- **THEN** it ends on beat 2 and a rest follows, without a tie

#### Scenario: A real rest
- **WHEN** an eighth or more lies between two notes
- **THEN** the rest is written

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with notes was built by score-pipeline-v47 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `short-rests` and stays readable
