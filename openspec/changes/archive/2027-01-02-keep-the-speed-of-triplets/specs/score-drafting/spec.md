## ADDED Requirements
### Requirement: Triplets keep their speed and their beat
Where the drum hits divide the tracked beats in three and most snares lie on every other one of these beats, the score SHALL keep their speed. Where such beats lie on the second or third stroke of the triplet, for the whole song or a part of it, the score SHALL move them onto the stroke that the kicks and the snares mark.

#### Scenario: Metal in triplets at 120
- **WHEN** the drums play three strokes to each of 120 beats a minute, with the snare on beats 2 and 4, and the tracker follows 120
- **THEN** the score is written at 120 and not at 90

#### Scenario: Sixteenths of a slower song
- **WHEN** the same strokes have a snare on every other beat of 90 beats a minute
- **THEN** the score is written at 90

#### Scenario: A tracker on the second stroke
- **WHEN** the tracked beats lie a third of a beat beside the snares
- **THEN** the beats of the score lie on the snares
