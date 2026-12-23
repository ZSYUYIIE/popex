## ADDED Requirements

### Requirement: Covered drums are known by the hits around them
In every source, the evidence for a drum at an onset SHALL include whether the same drum sounds half a beat, a beat, one bar and two bars away, and whether the onset sounds like the other hits of that drum in the same recording. A hit SHALL only be written where an onset was heard, and a faint sign where that drum does not recur SHALL NOT count as one.

#### Scenario: A kick under a bass note
- **WHEN** a kick falls on beats 1 and 3 of every bar and a loud bass note covers one of them
- **THEN** that kick is written too, with a confidence that follows its evidence

#### Scenario: A bass note without a kick
- **WHEN** a bass note starts and keeps ringing where no kick is played
- **THEN** its hum in the lows is not taken for the thump of a kick

#### Scenario: A faint thump off the pattern
- **WHEN** an equally faint sign of a kick shows at a place where no kick recurs
- **THEN** no kick is written there

#### Scenario: A single clear hit
- **WHEN** a drums stem holds one clear snare hit and nothing around it
- **THEN** the snare is written

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits of a full mix was built from `stem-notes-onset-v16` or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `drum-rhythm` and stays readable

## MODIFIED Requirements

### Requirement: One instrument playing alone is not a drum part
A piano, guitar or other struck instrument playing a piece by itself SHALL NOT be heard as drums, however loudly it plays. In a full mix, a drum hit with weak evidence SHALL be kept only as a possible one, and only within a steady drum part, where at least two kinds of drum keep coming back clearly.

#### Scenario: A loud piano piece
- **WHEN** a piano sonata with loud low octaves and short chords is transcribed from the full mix
- **THEN** no percussion events are written, and the bars are found from the notes

#### Scenario: Stormy chords
- **WHEN** the sudden low chords of a piano piece sound like kicks, and a few faintly like toms
- **THEN** no percussion events are written, because no second kind of drum is clear

#### Scenario: Quiet drums in a band
- **WHEN** drums play softly under a full band
- **THEN** their hits are written with a low confidence where a steady drum part shows

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits was built from `stem-notes-onset-v9` or earlier
- **THEN** it is marked out of date with the reason `struck-notes`, stays readable, and drafting again hears the drums anew
