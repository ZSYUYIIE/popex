## RENAMED Requirements

- FROM: `### Requirement: A player's short gap is not written as a rest`
- TO: `### Requirement: A short gap is not written as a rest`

## MODIFIED Requirements

### Requirement: A short gap is not written as a rest
A note SHALL be written until the next note of its line starts where at most a beat lies between them, but not over a bar line, and not into or out of a triplet beat. Where one of the two starts between the eighths, a rest on a beat between them SHALL stay. Longer rests SHALL be written. In the notation, each hand of an accompaniment SHALL do the same. The times that were heard, and a length the musician has set, SHALL NOT change.

#### Scenario: Detached eighths
- **WHEN** a line on sixteenths has notes on every eighth, each held for half of it
- **THEN** they are written as eighths without rests between them

#### Scenario: Chords on every beat
- **WHEN** chords on every beat are heard for half a beat each
- **THEN** they are written as quarter notes

#### Scenario: Let go a little late
- **WHEN** a note on a line of sixteenths starts before beat 2, is held a sixteenth past it, and the next note comes more than a beat later
- **THEN** it ends on beat 2 and a rest follows, without a tie

#### Scenario: A real rest
- **WHEN** more than a beat lies between two notes
- **THEN** the rest is written

#### Scenario: A corrected length
- **WHEN** the musician makes a chord note of the accompaniment shorter
- **THEN** the notation shows that length and the rest after it

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with notes was built by score-pipeline-v53 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `short-rests` and stays readable
