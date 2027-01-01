## MODIFIED Requirements

### Requirement: Swing is written at the speed that is played
When the cymbals swing and the bass walks, the draft SHALL take as beats those under which the short strokes fall two thirds into the beat and the bass walks, also where the tracker followed every other beat, three beats for every four, two for every three, or the short strokes. A review note SHALL say so. Music that fits no such way SHALL keep its tracked beats, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: Swing tracked at half its speed
- **WHEN** a swing piece at 196 is tracked at 98
- **THEN** the draft is written at 196 and a note names both tempos

#### Scenario: The short strokes are followed
- **WHEN** the tracked beats slip onto the short strokes of the ride cymbal
- **THEN** the beats are moved back to the walking bass

#### Scenario: A shuffle
- **WHEN** strokes swing but the bass plays on every other beat alone
- **THEN** the tracked beats stay

#### Scenario: Two beats followed in a bar of three
- **WHEN** a jazz waltz at 190 is tracked at 127
- **THEN** the draft is written at 190
