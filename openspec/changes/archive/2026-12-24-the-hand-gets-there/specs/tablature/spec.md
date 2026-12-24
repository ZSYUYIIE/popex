## ADDED Requirements

### Requirement: The hand gets to every fret in time
Fingering SHALL weigh how much time the hand has between two chords. Where it cannot get to a note far from its position and back in time, the highest or the lowest note of the chord, or a single note, SHALL stay without a fret, marked `unplayable`, and the rest SHALL be fingered where the hand is. It SHALL keep its place on the standard staff. With enough time every note in range that fits a chord shape SHALL get a fret.

#### Scenario: One high note between chords in a hurry
- **WHEN** chords at fret 3 sound on every eighth and one of them is a single note at fret 17
- **THEN** that note has no fret, the chords stay at fret 3, and the review counts it

#### Scenario: The same with time to move
- **WHEN** two seconds lie before and after the high note
- **THEN** it is fingered at fret 17

#### Scenario: A run up the neck
- **WHEN** a line climbs step by step from the open strings to fret 17 in sixteenths
- **THEN** every note has a fret

#### Scenario: Older scores with a guitar line
- **WHEN** a score with a guitar line was built by score-pipeline-v54 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `guitar-reach` and stays readable
