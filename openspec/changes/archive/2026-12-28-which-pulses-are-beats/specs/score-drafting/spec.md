## MODIFIED Requirements

### Requirement: Beats between the tracked beats are found
In 4/4 with drums, the moments halfway between the tracked beats SHALL be tried as beats. The score SHALL stand on them only when the drums, bass and harmony fit clearly better there than on the tracked beats, whether these are counted as beats or as eighths. A review note SHALL say so.

#### Scenario: A tracker that follows the hi-hats
- **WHEN** a song has the kick on beat 1, the snare on beats 2 and 4, and the tracked beats all lie halfway between its beats
- **THEN** the bars start on beat 1 and the review notes say that the beat was first followed half a beat off

#### Scenario: Beats that are right
- **WHEN** the tracked beats are the beats, under a plain, syncopated, busy or four on the floor pattern
- **THEN** the score stands on them as before

#### Scenario: What the musician said comes first
- **WHEN** the musician tapped every beat, or set a bar line on a tracked beat
- **THEN** the score stands on the tapped or tracked beats

#### Scenario: A whole song beside its beats
- **WHEN** every stretch of a song of several minutes says that its beats lie between the tracked ones
- **THEN** the bars stand on the moments between, however the song as a whole could be read

## ADDED Requirements

### Requirement: A slow song with drums keeps its tempo in a near tie
In 4/4 with drums, where the tracked pulses are about as likely eighths as beats, the score SHALL count them as eighths and be written at the slower tempo. Stretches that fit neither way SHALL have no say. A review note SHALL name both tempos and say how to choose the faster one. A tempo the musician set SHALL stay.

#### Scenario: A ballad tracked in eighths
- **WHEN** a song at 60 with a lively drummer is tracked at 120, and both ways to count it are about as likely
- **THEN** it is written at 60, and a review note names 120

#### Scenario: A song at 120
- **WHEN** the tracked pulses are clearly likelier to be beats, or the tracker loses half a beat in the middle of the song
- **THEN** it is written at 120
