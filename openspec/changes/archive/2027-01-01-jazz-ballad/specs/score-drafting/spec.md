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
- **WHEN** strokes swing at 130 but the bass plays on every other beat alone
- **THEN** the tracked beats stay

#### Scenario: Two beats followed in a bar of three
- **WHEN** a jazz waltz at 190 is tracked at 127
- **THEN** the draft is written at 190

## ADDED Requirements

### Requirement: A jazz ballad is written in four
When the strokes of a song clearly swing at 45 to 80 beats a minute and its bass plays every other beat, the draft SHALL take those as the beats, also where the tracker followed three beats for every two, or the thirds of the beat. Triplets in the other parts SHALL NOT turn swing into 12/8. A song whose strokes play the first third of the beat too SHALL stay in 12/8 or 6/8, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: A ballad with brushes
- **WHEN** a jazz ballad in 4/4 at 60 with brushes and a bass on beats 1 and 3 is tracked at 90
- **THEN** it is written in 4/4 at 60

#### Scenario: A slow rock song in 12/8
- **WHEN** the hi-hat plays all three thirds of every beat at 60
- **THEN** it is written in 12/8 or 6/8 as before
