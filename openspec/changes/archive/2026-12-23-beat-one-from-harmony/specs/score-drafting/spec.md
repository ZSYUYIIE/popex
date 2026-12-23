## ADDED Requirements

### Requirement: Harmony tells beat 1 from beat 3
In 4/4, when kick and snare repeat every half bar, the bar SHALL start on the strong beat where the harmony moves further. The score SHALL call that bar start confirmed only when the evidence makes it likely enough, and SHALL otherwise say that it is unconfirmed.

#### Scenario: Two chords in every bar
- **WHEN** a pop song plays C and G in one bar and Am and F in the next, with a kick on beats 1 and 3
- **THEN** its bars start on C and on Am

#### Scenario: Chords that take turns
- **WHEN** two chords alternate on beats 1 and 3 and nothing else tells the halves apart
- **THEN** bars start on one of them, never on the backbeat, and the score says that beat 1 is unconfirmed
