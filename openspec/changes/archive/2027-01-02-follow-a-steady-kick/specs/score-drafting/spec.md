## ADDED Requirements
### Requirement: A steady kick says how fast the beat goes
Where nearly all kicks of a song lie on one even line, and the tracked beats go at a speed that does not fit that line, the score SHALL take the line as its beat. A kick on every other tracked beat SHALL NOT change the speed. Where a kick plays once in nearly every beat, hi-hats that seem to swing SHALL NOT place the beat elsewhere.

#### Scenario: A tracker that lost the tempo
- **WHEN** a techno piece at 132 has a kick on every beat, and the tracker follows 105 beats a minute
- **THEN** the score is written at 132, with its beats on the kick

#### Scenario: Rock with a kick on every other beat
- **WHEN** the kick plays evenly on beats 1 and 3
- **THEN** the speed stays as it was found

#### Scenario: Hi-hats beside the kick
- **WHEN** the kick lies between all tracked beats and the hi-hats look like swing
- **THEN** the beats are moved onto the kick, and the song is not called swing

## MODIFIED Requirements
### Requirement: The beat lies on a kick that plays all the time
Where the kick plays between nearly all tracked beats and seldom on one of them, the score SHALL move its beats by half a beat onto the kick. A kick that is heard on many of the tracked beats as well SHALL move nothing when a snare is on many of them too. Without one, the beats SHALL lie where the kick is heard more often.

#### Scenario: Dance music without a snare
- **WHEN** a song has a kick on every beat, and the tracker followed the open hi-hat between them
- **THEN** the bar lines of the score lie on the kick

#### Scenario: Metal with its kick all over the bar
- **WHEN** the tracked beats are right and the kick is heard between them more often than on them
- **THEN** the beats stay

#### Scenario: A bass between the beats that sounds like a kick
- **WHEN** kicks are heard on most tracked beats and on nearly all places between them, and hardly any snare is on a tracked beat
- **THEN** the beats lie between the tracked ones
