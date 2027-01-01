## ADDED Requirements
### Requirement: Written notes and drums follow the count
Notes, drum hits and bars of a line or of the drums that a musician wrote SHALL stay at their moment in the recording when the song is drafted again with other bar lines, another tempo, time signature or shorter bars. Lengths SHALL stay the same in time, or become the nearest that can be written. What has no beat to stand on in the new count SHALL be reported and SHALL change nothing.

#### Scenario: Bar lines moved by a beat
- **WHEN** a note was added on beat 2 of bar 12, the bar lines are moved one beat later and the song is drafted again
- **THEN** the note stands on beat 1 of the bar that now holds that moment

#### Scenario: Twice the tempo
- **WHEN** the drums of a bar were written and the song is drafted again at twice the tempo
- **THEN** they fill the two bars that the old bar has become, and the bars beside them keep their drums

#### Scenario: No place for it
- **WHEN** a hit was written on a sixteenth and the song is drafted again at half the tempo
- **THEN** the hit is listed as not applied

#### Scenario: Log from an earlier version
- **WHEN** PopEx starts with corrections that remember only the start of their bar, and that bar still starts there
- **THEN** they learn the beats of that bar and follow the count from then on
