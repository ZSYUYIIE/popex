## ADDED Requirements
### Requirement: Fast music in triplets is written in 12/8
A song in four whose notes between the beats lie mostly on both thirds of the beat SHALL be written in 12/8 up to 145 beats a minute. Above 120 fewer such notes SHALL be enough when the drums divide the beat in three and the snare has its backbeat there. Music that plays on the second third but hardly on the first, as swing and shuffles do, SHALL stay in 4/4.

#### Scenario: Metal in triplets at 135
- **WHEN** guitars and drums play three strokes to each of 135 beats a minute
- **THEN** the score is in 12/8 and every stroke is an eighth note

#### Scenario: A fast shuffle
- **WHEN** a shuffle at 139 has most of its other notes on the second third of the beat
- **THEN** it stays in 4/4
