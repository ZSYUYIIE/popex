## ADDED Requirements

### Requirement: Swing is written at the speed that is played
When the cymbals swing and the bass walks, the draft SHALL take as beats those under which the short strokes fall two thirds into the beat and the bass walks, also where the tracker followed every other beat, three beats for every four, or the short strokes. A review note SHALL say so. Music that fits no such way SHALL keep its tracked beats, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: Swing tracked at half its speed
- **WHEN** a swing piece at 196 is tracked at 98
- **THEN** the draft is written at 196 and a note names both tempos

#### Scenario: The short strokes are followed
- **WHEN** the tracked beats slip onto the short strokes of the ride cymbal
- **THEN** the beats are moved back to the walking bass

#### Scenario: A shuffle
- **WHEN** strokes swing but the bass plays on every other beat alone
- **THEN** the tracked beats stay

### Requirement: Running sixteenths are not written as thirty-seconds
When the beats are tracked at 110 a minute or more and sixteenths run between them, the draft SHALL NOT be written at half that tempo.

#### Scenario: Fast guitar over drums in half time
- **WHEN** hi-hats play sixteenths at 144 with a snare on beat 3 alone
- **THEN** the draft is written at 144
